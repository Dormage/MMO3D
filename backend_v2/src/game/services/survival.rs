//! Timed PvE survival arena.
//!
//! The run keeps ten live monsters. Each spawn picks a random species from the
//! roster and a random walkable point in the court. A kill replaces the slot
//! immediately, so the player always has the next target available.
//!
//! The arena reuses the shared court map. Monsters carry `arena_match = run id`
//! and the player's session points at a private `arena-<run id>` region string,
//! so combat frames and hostility stay isolated from ranked matches even when
//! both kinds of arena are active on the same map.

use indexmap::IndexMap;
use rand::Rng;

use crate::events::event::Phase;
use crate::events::{CombatEvent, Event, SurvivalEvent, SurvivalOutcome};
use crate::game::combat::core::cleanup;
use crate::game::models::session::Session;
use crate::game::services::arena;
use crate::protocol::messages::arena_update::ArenaUpdate;
use crate::sim::state::Sim;
use crate::storage::store::WornItem;

/// One minute at the fixed 100 tick server rate.
const DURATION_TICKS: u64 = 6_000;
/// The result dialog waits one minute for the client acknowledgement.
const RESULT_TIMEOUT_TICKS: u64 = 6_000;
/// The run keeps this many live monsters.
const MOBS: usize = 10;
const AGGRO: f64 = 6.0;
const LEASH: f64 = 60.0;
const WANDER: f64 = 0.0;
const TICK_MS: u64 = 10;
const TITLE: &str = "Survival Arena";
/// Region monster ids stay below ten million. Arena actors allocate from a
/// separate monotonic serial so a replacement can spawn while the corpse is
/// still waiting for removal.
const ACTOR_BASE: i64 = 20_000_000;
/// A mixed low-tier roster. Each spawn picks one species at random.
pub(crate) const ROSTER: [&str; 4] = [
    "gloomfang",
    "road_knife",
    "mire_harrower",
    "crystal_serpent",
];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Status {
    Active,
    AwaitingAck,
}

#[derive(Debug, Clone)]
pub(crate) struct Slot {
    pub actor: Option<i64>,
}

#[derive(Debug, Clone)]
pub(crate) struct Run {
    pub id: i64,
    pub player: i64,
    pub started: u64,
    pub deadline: u64,
    pub finished: u64,
    pub status: Status,
    pub outcome: Option<SurvivalOutcome>,
    pub kills: u32,
    pub damage: u64,
    pub highest_hit: u32,
    pub taken: u64,
    /// What the player wore when the run began.
    pub gear: Vec<WornItem>,
    /// Place on the leaderboard once finished, or zero.
    pub place: u8,
    /// The client understands `SurvivalStats`.
    pub detailed: bool,
    pub slots: Vec<Slot>,
}

#[derive(Debug, Default)]
pub struct Survival {
    pub(crate) runs: IndexMap<i64, Run>,
    serial: i64,
}

/// Start a run from the Varric desk. The arena request handler emits the event.
pub(crate) fn start(sim: &mut Sim, player: i64, detailed: bool) -> Vec<Event> {
    let Some(session) = sim.session_for_character(player).cloned() else {
        return Vec::new();
    };
    let id = session.character_id;
    if session.in_arena() || !arena::at_desk(sim, id) {
        arena::tell(sim, &session, "Talk to Varric nearby.");
        return Vec::new();
    }
    if let Err(error) = sim.world.ensure_arena() {
        eprintln!("[survival] loading arena map: {error:#}");
        arena::tell(sim, &session, "Arena unavailable.");
        return Vec::new();
    }
    if sim.world.map("arena").is_none_or(|map| map.size() == 0) {
        eprintln!("[survival] arena map has no walkable nodes");
        arena::tell(sim, &session, "Arena unavailable.");
        return Vec::new();
    }
    let Some((index, key, mut taken)) = arena::take_session(sim, id) else {
        return Vec::new();
    };
    sim.arena.serial = sim.arena.serial.saturating_add(1);
    let run_id = sim.arena.serial;
    let events = enter(sim, &mut taken, run_id, detailed);
    sim.sessions.shift_insert(index, key, taken);
    events
}

fn enter(sim: &mut Sim, session: &mut Session, run_id: i64, detailed: bool) -> Vec<Event> {
    let key = format!("arena-{run_id}");
    let mut events = arena::enter_arena(sim, session, (0, 0), key.clone(), run_id, false);
    if session.arena_original.is_none() {
        return events;
    }
    let started = sim.tick;
    let gear = sim
        .inventories
        .get(&session.character_id)
        .map(|inventory| inventory.bag.equipment())
        .unwrap_or_default()
        .into_iter()
        .map(|(slot, item)| WornItem {
            slot,
            key: item.key,
            tier: item.tier,
        })
        .collect();
    let slots = (0..MOBS).map(|_| Slot { actor: None }).collect();
    sim.survival.runs.insert(
        run_id,
        Run {
            id: run_id,
            player: session.character_id,
            started,
            deadline: started + DURATION_TICKS,
            finished: 0,
            status: Status::Active,
            outcome: None,
            kills: 0,
            damage: 0,
            highest_hit: 0,
            taken: 0,
            gear,
            place: 0,
            detailed,
            slots,
        },
    );
    session.survival_id = Some(run_id);
    session.viewing = false;
    sync_session(sim, session);
    for slot in 0..MOBS {
        events.push(Event::Survival(SurvivalEvent::Spawn { run: run_id, slot }));
    }
    events
}

/// A minute elapsed or the player fell.
pub(crate) fn after(sim: &Sim, now: u64) -> Vec<Event> {
    let mut events = Vec::new();
    for run in sim.survival.runs.values() {
        if run.status != Status::Active {
            continue;
        }
        let dead = sim
            .combat
            .actor(run.player)
            .is_some_and(|actor| actor.hp <= 0);
        if dead {
            events.push(Event::Survival(SurvivalEvent::Finish {
                run: run.id,
                outcome: SurvivalOutcome::Defeated,
            }));
        } else if now >= run.deadline {
            events.push(Event::Survival(SurvivalEvent::Finish {
                run: run.id,
                outcome: SurvivalOutcome::Survived,
            }));
        }
    }
    events
}

/// Count final damage between the run's player and the monsters of that run.
pub(crate) fn record_damage(sim: &mut Sim, source: i64, target: i64, amount: i32) -> Vec<Event> {
    if amount <= 0 {
        return Vec::new();
    }
    let scope = |id: i64, hero: bool| {
        sim.combat
            .actor(id)
            .filter(|actor| {
                if hero {
                    actor.is_hero()
                } else {
                    actor.is_monster()
                }
            })
            .and_then(|actor| actor.arena_match)
    };
    let dealt = scope(source, true).filter(|run| scope(target, false) == Some(*run));
    // The attacker may already be gone when a lingering effect ticks.
    let taken = scope(target, true);
    if let Some(run) = dealt.and_then(|id| sim.survival.runs.get_mut(&id))
        && run.status == Status::Active
        && run.player == source
    {
        run.damage = run.damage.saturating_add(amount as u64);
        run.highest_hit = run.highest_hit.max(amount as u32);
    }
    if let Some(run) = taken.and_then(|id| sim.survival.runs.get_mut(&id))
        && run.status == Status::Active
        && run.player == target
    {
        run.taken = run.taken.saturating_add(amount as u64);
    }
    Vec::new()
}

/// Clear the dead monster's slot and replace it immediately while the run is active.
pub(crate) fn record_kill(
    sim: &mut Sim,
    run_id: i64,
    actor: i64,
    _killer: Option<i64>,
) -> Vec<Event> {
    let Some(run) = sim.survival.runs.get_mut(&run_id) else {
        return Vec::new();
    };
    if run.status != Status::Active {
        return Vec::new();
    }
    let Some(slot) = run.slots.iter().position(|slot| slot.actor == Some(actor)) else {
        return Vec::new();
    };
    run.slots[slot].actor = None;
    run.kills = run.kills.saturating_add(1);
    vec![Event::Survival(SurvivalEvent::Spawn { run: run_id, slot })]
}

/// Create one monster in a run slot at a random walkable point.
pub(crate) fn spawn(sim: &mut Sim, run_id: i64, slot: usize) -> Vec<Event> {
    let Some(run) = sim.survival.runs.get(&run_id) else {
        return Vec::new();
    };
    if run.status != Status::Active || slot >= run.slots.len() || run.slots[slot].actor.is_some() {
        return Vec::new();
    }
    let mut random = rand::rng();
    let species = ROSTER[random.random_range(0..ROSTER.len())];
    if sim.catalogs.combat.monster(species).is_none() {
        eprintln!("[survival] missing roster species {species}");
        return Vec::new();
    }
    let point = {
        let Some(map) = sim.world.map("arena") else {
            eprintln!("[survival] arena map is not loaded");
            return Vec::new();
        };
        let nodes = map.size();
        if nodes == 0 {
            eprintln!("[survival] arena map has no walkable nodes");
            return Vec::new();
        }
        map.point(random.random_range(0..nodes) as i32)
    };
    sim.survival.serial = sim.survival.serial.saturating_add(1);
    let actor = ACTOR_BASE.saturating_add(sim.survival.serial);
    if actor > i64::from(i32::MAX) {
        eprintln!("[survival] actor id overflow");
        return Vec::new();
    }
    if sim.combat.actor(actor).is_some() {
        eprintln!("[survival] actor id {actor} already exists");
        return Vec::new();
    }
    let Some(run) = sim.survival.runs.get_mut(&run_id) else {
        return Vec::new();
    };
    run.slots[slot].actor = Some(actor);
    vec![Event::Combat(CombatEvent::MonsterSpawn {
        actor,
        species: species.to_string(),
        region: "arena".to_string(),
        point,
        aggro: AGGRO,
        leash: LEASH,
        wander: WANDER,
        arena_match: Some(run_id),
    })]
}

/// End an active run, freeze the court, remove its monsters, and send the score.
pub(crate) fn finish(sim: &mut Sim, run_id: i64, outcome: SurvivalOutcome) -> Vec<Event> {
    let Some(run) = sim.survival.runs.get(&run_id).cloned() else {
        return Vec::new();
    };
    if run.status != Status::Active {
        return Vec::new();
    }
    let now = sim.tick;
    let player = run.player;
    if sim.session_for_character(player).is_none() {
        cleanup_run(sim, &run);
        return Vec::new();
    }

    let mut events = cleanup::leave_battle(sim, player);
    events = arena::stop_events_now(sim, events);
    sim.world.stop(player, now as i64);
    if let Some(actor) = sim.combat.actor_mut(player) {
        actor.frozen = true;
        actor.dead = false;
        actor.hp = actor.max_hp();
        actor.revive_at = 0;
        actor.target = None;
        actor.foes.clear();
        actor.engaged_until = 0;
        actor.opponent = None;
        actor.action = None;
        actor.suspended_action = None;
        actor.gcd_until = 0;
        actor.next_attack = 0;
        actor.item_cooldowns.clear();
        actor.cooldowns.clear();
        actor.pending_skill = None;
    }

    let mut monsters = Vec::new();
    if let Some(run) = sim.survival.runs.get_mut(&run_id) {
        run.status = Status::AwaitingAck;
        run.outcome = Some(outcome);
        run.finished = now;
        for slot in &mut run.slots {
            if let Some(actor) = slot.actor.take() {
                monsters.push(actor);
            }
        }
    }
    for actor in monsters {
        if let Some(monster) = sim.combat.actor_mut(actor) {
            monster.frozen = true;
            monster.target = None;
            monster.action = None;
            monster.suspended_action = None;
        }
        sim.world.stop(actor, now as i64);
        events.push(Event::Combat(CombatEvent::MonsterRemove { actor }));
    }

    submit(sim, run_id);
    if let Some(run) = sim.survival.runs.get(&run_id)
        && let Some(session) = sim.session_for_character(player).cloned()
    {
        send_result(sim, &session, run);
    }
    events.push(Event::Scheduled {
        at: now.saturating_add(RESULT_TIMEOUT_TICKS),
        phase: Phase::Simulation,
        event: Box::new(Event::Survival(SurvivalEvent::SafetyTimeout {
            run: run_id,
        })),
    });
    events
}

/// The client closed the result. Return the player to the saved town position.
pub(crate) fn acknowledge(sim: &mut Sim, run_id: i64) -> Vec<Event> {
    let Some(run) = sim.survival.runs.get(&run_id) else {
        return Vec::new();
    };
    if run.status != Status::AwaitingAck {
        return Vec::new();
    }
    let player = run.player;
    sim.survival.runs.shift_remove(&run_id);
    arena::return_character(sim, player, "Survival arena complete.");
    Vec::new()
}

/// The result was never acknowledged.
pub(crate) fn safety_timeout(sim: &mut Sim, run_id: i64) -> Vec<Event> {
    if sim
        .survival
        .runs
        .get(&run_id)
        .is_some_and(|run| run.status == Status::AwaitingAck)
    {
        return acknowledge(sim, run_id);
    }
    Vec::new()
}

/// Remove a run when its session retires, including while the result is open.
pub(crate) fn retire(sim: &mut Sim, session: &mut Session) {
    let Some(run_id) = session.survival_id.take() else {
        return;
    };
    if let Some(run) = sim.survival.runs.shift_remove(&run_id) {
        for slot in run.slots {
            if let Some(actor) = slot.actor {
                sim.combat.remove_actor(actor);
            }
        }
    }
    arena::restore_session(sim, session, "");
}

fn cleanup_run(sim: &mut Sim, run: &Run) {
    sim.survival.runs.shift_remove(&run.id);
    for slot in &run.slots {
        if let Some(actor) = slot.actor {
            sim.combat.remove_actor(actor);
        }
    }
}

fn survival_ms(run: &Run) -> u32 {
    run.finished
        .saturating_sub(run.started)
        .saturating_mul(TICK_MS)
        .min(u64::from(u32::MAX)) as u32
}

/// Save a finished run and remember the place it took.
fn submit(sim: &mut Sim, run_id: i64) {
    let Some(run) = sim.survival.runs.get(&run_id) else {
        return;
    };
    let place = sim.store.submit_survival(
        run.player,
        run.damage as i64,
        i64::from(survival_ms(run)),
        i64::from(run.kills),
        &run.gear,
        sim.now_ms,
    );
    let place = place.unwrap_or_else(|error| {
        eprintln!("[survival] saving run: {error:#}");
        None
    });
    if let Some(run) = sim.survival.runs.get_mut(&run_id) {
        run.place = place.unwrap_or(0);
    }
}

/// The best attempts, for the leaderboard at the Varric desk.
pub(crate) fn ranking(sim: &Sim, session: &Session) {
    match sim.store.survival_ranking() {
        Ok(rows) => arena::send(sim, session, &ArenaUpdate::SurvivalRanking { rows }),
        Err(error) => {
            eprintln!("[survival] ranking: {error:#}");
            arena::tell(sim, session, "Rankings unavailable.");
        }
    }
}

fn send_result(sim: &Sim, session: &Session, run: &Run) {
    let Some(outcome) = run.outcome else {
        return;
    };
    let message = if run.detailed {
        ArenaUpdate::SurvivalStats {
            run_id: run.id as u64,
            result: outcome.code(),
            survival_ms: survival_ms(run),
            kills: run.kills,
            damage: run.damage,
            highest_hit: run.highest_hit,
            damage_taken: run.taken,
            place: run.place,
        }
    } else {
        ArenaUpdate::SurvivalResult {
            run_id: run.id as u64,
            result: outcome.code(),
            survival_ms: survival_ms(run),
            kills: run.kills,
            damage: run.damage,
        }
    };
    arena::send(sim, session, &message);
}

/// Re-send the current run packet after a resume.
pub(crate) fn sync_session(sim: &Sim, session: &Session) {
    let Some(run_id) = session.survival_id else {
        return;
    };
    let Some(run) = sim.survival.runs.get(&run_id) else {
        return;
    };
    match run.status {
        Status::Active => {
            let message = ArenaUpdate::Enter {
                title: TITLE.to_string(),
                start: run.started,
                end: run.deadline,
                watch: false,
                a: run.player,
                b: 0,
                teams: None,
            };
            arena::send(sim, session, &message);
        }
        Status::AwaitingAck => send_result(sim, session, run),
    }
}
