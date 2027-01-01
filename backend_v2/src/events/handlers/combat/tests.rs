use std::path::Path;
use std::sync::Arc;

use crate::config::Config;
use crate::content::Catalogs;
use crate::content::combat::CombatCatalog;
use crate::content::items::ItemCatalog;
use crate::content::monsters::MonsterCatalog;
use crate::content::quests::QuestCatalog;
use crate::events::handlers::dispatch;
use crate::events::{
    AbilityEvent, ChestEvent, CombatEvent, DuelOutcome, Engine, Event, Metrics, TickEvent,
};
use crate::game::combat::core::stats::Stat;
use crate::game::combat::core::{actions, effects};
use crate::game::combat::raid;
use crate::game::combat::state::action::{
    AbilityPhase, ActionSource, ActionState, DamageOrigin, DamageSpec,
};
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::effect::{EffectApply, EffectInstance};
use crate::game::combat::state::monster::MonsterMemory;
use crate::game::models::combat::Hero;
use crate::game::models::inventory::{Bag, Inventory};
use crate::game::models::movement::{MovementOwner, MovementState};
use crate::game::models::nav::Point;
use crate::game::models::session::Session;
use crate::game::services::travel as step;
use crate::game::services::world::{World, WorldResult};
use crate::ids::ConnId;
use crate::protocol::net::ConnectionRegistry;
use crate::sim::state::{Sim, SimServices};
use crate::sim::status::LiveStatus;
use crate::storage::Store;
use crate::storage::market::BlackMarket;

pub(crate) fn sim() -> Sim {
    sim_with_regions(&["town", "wetlands"])
}

pub(super) fn sim_with_regions(regions: &[&str]) -> Sim {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
    let directory = tempfile::tempdir().unwrap();
    let db = directory.path().join("combat.sqlite");
    let config = Arc::new(
        Config::from_args([
            "--root".to_string(),
            root.display().to_string(),
            "--db".to_string(),
            db.display().to_string(),
        ])
        .unwrap(),
    );
    let world = World::load_regions(&root.join("backend_v2/maps"), regions).unwrap();
    let store = Arc::new(Store::open(config.db_path.clone()).unwrap());
    let market =
        Arc::new(BlackMarket::load(store.clone(), &root.join("data/black_market.json")).unwrap());
    let catalogs = Arc::new(Catalogs {
        combat: Arc::new(CombatCatalog::load(root.join("data")).unwrap()),
        items: Arc::new(
            ItemCatalog::load(
                root.join("backend_v2/data/inventory.json"),
                root.join("data/crafting.json"),
                root.join("data/equipment.json"),
            )
            .unwrap(),
        ),
        monsters: Arc::new(
            MonsterCatalog::load(root.join("data"), root.join("backend_v2/data")).unwrap(),
        ),
        quests: Arc::new(
            QuestCatalog::load(
                root.join("data/quests.json"),
                root.join("assets/audio"),
                root.join("voice_source"),
            )
            .unwrap(),
        ),
    });
    let mut sim = Sim::new(
        config,
        Arc::new(ConnectionRegistry::new()),
        Arc::new(LiveStatus::new()),
        world,
        catalogs,
        {
            let (events, input) = crate::sim::run::channel();
            std::mem::forget(input);
            events
        },
        SimServices { store, market },
    );
    sim.now_ms = 1_000_000;
    sim
}

fn add_active_hero(sim: &mut Sim, id: i64, region: &str) {
    let inventory = Inventory::new(id, Bag::default());
    sim.heroes
        .insert(id, Hero::new(id, &inventory, &sim.catalogs.items));
    let _ = sim.world.spawn(id, region);
}

fn add_damage_source(sim: &mut Sim, id: i64, region: &str) {
    let mut hero = Combatant::new_hero(id, format!("Hero {id}"), Some(Point::new(0, 0, 0)));
    hero.region = Some(region.to_string());
    sim.combat.insert_actor(hero);
}

fn raid_sim() -> Sim {
    sim_with_regions(&["dragon_lair"])
}

fn raid_hero(sim: &mut Sim, id: i64, point: Point) {
    let mut hero = Combatant::new_hero(id, format!("Hero {id}"), Some(point));
    hero.region = Some("dragon_lair".to_string());
    sim.combat.insert_actor(hero);
}

fn raid_monster(sim: &mut Sim, id: i64, species: &str, point: Point) {
    let definition = sim.catalogs.combat.monster(species).unwrap().clone();
    let mut actor = Combatant::from_monster(id, &definition, Some(point));
    actor.region = Some("dragon_lair".to_string());
    sim.combat.insert_actor(actor);
}

fn population_raid_monster(sim: &mut Sim, species: &str) -> i64 {
    let spec = sim
        .monsters
        .due("dragon_lair", 0)
        .into_iter()
        .find(|spec| spec.species == species)
        .unwrap();
    raid_monster(sim, spec.id, species, spec.point);
    spec.id
}

fn run_many(sim: &mut Sim, events: Vec<Event>) -> Vec<&'static str> {
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    for event in events {
        engine.enqueue(event);
    }
    let mut names = Vec::new();
    engine.drain(sim.tick, &mut |event| {
        names.push(event.name());
        dispatch(sim, event)
    });
    names
}

fn duel() -> Sim {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    sim.combat.insert_actor(Combatant::new_monster(
        2,
        "dummy",
        "Dummy",
        500,
        0.4,
        Some(Point::new(1000, 0, 0)),
        10,
        10,
        10,
        0,
    ));
    sim.combat.actor_mut(1).unwrap().target = Some(2);
    sim
}

fn duel_pair() -> Sim {
    let mut sim = sim();
    let left = Combatant::new_hero(1, "Left", Some(Point::new(0, 0, 0)));
    let right = Combatant::new_hero(2, "Right", Some(Point::new(1000, 0, 0)));
    sim.combat.insert_actor(left);
    sim.combat.insert_actor(right);
    for (conn, id, name) in [(1, 1, "Left"), (2, 2, "Right")] {
        sim.sessions.insert(
            ConnId(conn),
            Session::new(
                ConnId(conn),
                1,
                "user".to_string(),
                id,
                name.to_string(),
                "town".to_string(),
                0,
            ),
        );
    }
    sim
}

fn spawn_monster(sim: &mut Sim, id: i64, species: &str, point: Point) {
    let definition = sim.catalogs.combat.monster(species).unwrap().clone();
    let mut actor = Combatant::from_monster(id, &definition, Some(point));
    actor.target = Some(1);
    sim.combat.insert_actor(actor);
}

fn direct_damage(source: i64, target: i64, amount: i32) -> Event {
    let mut spec = DamageSpec::fixed(amount);
    spec.origin = DamageOrigin::Ability {
        action_id: 1,
        key: "test".to_string(),
        hit: 1,
    };
    Event::Combat(CombatEvent::DamageRequested {
        source,
        target,
        spec,
    })
}

fn damage_without_direct(source: i64, target: i64, amount: i32) -> Event {
    let mut spec = DamageSpec::fixed(amount);
    spec.tags.push("dot".to_string());
    Event::Combat(CombatEvent::DamageRequested {
        source,
        target,
        spec,
    })
}

fn ward(actor: &Combatant) -> Option<(i64, u64, i32)> {
    actor.memory.iter().find_map(|memory| match memory {
        MonsterMemory::Ward {
            owner,
            end_tick,
            seals,
        } => Some((*owner, *end_tick, *seals)),
        _ => None,
    })
}

fn prison(actor: &Combatant) -> Option<(i64, u64, i32)> {
    actor.memory.iter().find_map(|memory| match memory {
        MonsterMemory::Prison {
            target,
            end_tick,
            seals,
        } => Some((*target, *end_tick, *seals)),
        _ => None,
    })
}

fn start_monster_action(
    sim: &mut Sim,
    id: i64,
    slot: u8,
    key: &str,
) -> (crate::game::combat::state::action::ActionState, Engine) {
    let events = actions::start(sim, id, ActionSource::Monster, slot, key, Some(1)).unwrap();
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    for event in events {
        engine.enqueue(event);
    }
    drain(sim, &mut engine, sim.tick);
    let action = sim.combat.actor(id).unwrap().action.clone().unwrap();
    (action, engine)
}

fn start(sim: &mut Sim, key: &str, tier: i32, slot: u8, end_tick: u64) {
    sim.combat
        .actor_mut(1)
        .unwrap()
        .abilities
        .insert(slot, key.to_string());
    let mut action = ActionState::new(
        1,
        1,
        ActionSource::Equipment { slot },
        slot,
        key.to_string(),
        tier,
        Some(2),
        0,
        sim.tick,
        0,
        sim.tick,
        end_tick,
    );
    action.committed = true;
    sim.combat.actor_mut(1).unwrap().action = Some(action);
}

pub(super) fn drain(sim: &mut Sim, engine: &mut Engine, at: u64) -> Vec<&'static str> {
    let mut names = Vec::new();
    engine.drain(at, &mut |event| {
        names.push(event.name());
        dispatch(sim, event)
    });
    names
}

fn run(sim: &mut Sim, event: Event) -> Vec<&'static str> {
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(event);
    let mut names = Vec::new();
    engine.drain(sim.tick, &mut |event| {
        names.push(event.name());
        dispatch(sim, event)
    });
    names
}

/// The skill is over. The hero may already swing at the target again.
fn only_swings(sim: &Sim, id: i64) -> bool {
    let action = sim.combat.actor(id).unwrap().action.as_ref();
    action.is_none_or(|action| action.slot == 0)
}

fn resolve(sim: &mut Sim) -> Vec<&'static str> {
    run(
        sim,
        Event::Combat(CombatEvent::ActionResolved {
            actor: 1,
            action_id: 1,
        }),
    )
}

#[test]
fn longsword_t1_resolves_and_unlocks() {
    let mut sim = duel();
    start(&mut sim, "auto_attack_longsword_t1", 1, 0, 0);
    let names = resolve(&mut sim);
    assert!(
        names
            .iter()
            .any(|name| name.starts_with("combat.auto_attack_longsword_t1"))
    );
    assert!(sim.combat.actor(2).unwrap().hp < 500);
    assert!(only_swings(&sim, 1));
}

#[test]
fn hero_weapon_hit_applies_monster_defense() {
    let mut sim = duel();
    start(&mut sim, "auto_attack_longsword_t1", 1, 0, 0);
    resolve(&mut sim);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 478);
}

#[test]
fn flurry_consumes_poison_stacks_in_descending_order() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 2, "poison_stack", 1, 3);
    start(&mut sim, "flurry_t1", 1, 1, 0);
    resolve(&mut sim);
    let target = sim.combat.actor(2).unwrap();
    assert_eq!(target.hp, 458);
    assert!(target.effects.find_by_key("poison_stack").is_none());
}

#[test]
fn life_fracture_applies_life_decay_and_clamps_health() {
    let mut sim = duel();
    start(&mut sim, "life_fracture_t1", 1, 1, 0);
    resolve(&mut sim);
    let target = sim.combat.actor(2).unwrap();
    assert_eq!(target.max_hp(), 460);
    assert_eq!(target.hp, 460);
    let decay = target.effects.find_by_key("life_decay").unwrap();
    assert_eq!(decay.stacks, 1);
}

#[test]
fn relic_rolls_count_each_recent_living_boss_attacker_once() {
    let mut sim = duel();
    let point = Point::new(1000, 0, 0);
    spawn_monster(&mut sim, 2, "vorrakh", point);
    sim.combat.actor_mut(2).unwrap().region = Some("town".into());
    for id in [1, 3, 4, 5, 6, 7] {
        add_damage_source(&mut sim, id, "town");
    }
    run(&mut sim, direct_damage(3, 2, 60));
    sim.tick = 6_001;
    for id in [1, 4, 5, 6, 1] {
        run(&mut sim, direct_damage(id, 2, 60));
    }
    sim.combat.actor_mut(4).unwrap().hp = 0;
    sim.combat.actor_mut(5).unwrap().region = Some("desert".into());
    let boss = sim.combat.actor(2).unwrap();
    let mut rolls = 0;
    let drops = super::defeated::relic_drops(&sim, boss, point, point, || {
        rolls += 1;
        rolls == 2
    });
    assert_eq!(rolls, 2);
    assert!(matches!(drops.as_slice(), [Event::Inventory(
        crate::events::InventoryEvent::BossRelic { id: 6, species, .. }
    )] if species == "vorrakh"));
}

#[test]
fn life_fracture_skips_warded_bosses() {
    let mut sim = duel();
    spawn_monster(&mut sim, 2, "vorrakh", Point::new(1000, 0, 0));
    start(&mut sim, "life_fracture_t1", 1, 1, 0);
    resolve(&mut sim);
    assert!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("life_decay")
            .is_none()
    );
}

#[test]
fn burn_ticks_do_not_lifesteal() {
    let mut sim = duel();
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.hp = 400;
        hero.stats.set_base(Stat::Lifesteal, 50);
    }
    let id = apply_effect(&mut sim, 1, 2, "burn", 1, 3);
    tick(&mut sim, 2, id, 100);
    assert_eq!(sim.combat.actor(1).unwrap().hp, 400);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 494);
}

#[test]
fn dot_damage_does_not_trigger_monster_on_hit() {
    let mut sim = duel();
    spawn_monster(&mut sim, 2, "bilewraith", Point::new(1000, 0, 0));
    let id = apply_effect(&mut sim, 2, 1, "burn", 1, 1);
    tick(&mut sim, 1, id, 100);
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.hp, 498);
    assert!(hero.effects.find_by_key("poison_stack").is_none());
}

#[test]
fn hero_damage_requires_hostility() {
    let mut sim = duel_pair();
    run(&mut sim, direct_damage(1, 2, 10));
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);
}

#[test]
fn a_hero_heals_after_a_fight_even_with_the_enemy_still_selected() {
    let mut sim = duel();
    sim.combat.actor_mut(2).unwrap().point = Some(Point::new(15_000, 0, 0));
    let now = sim.tick;
    let hero = sim.combat.actor_mut(1).unwrap();
    hero.hp = 20;
    hero.engaged_until = now + 50;
    let update = || Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 });
    dispatch(&mut sim, update()).unwrap();
    assert_eq!(sim.combat.actor(1).unwrap().hp, 20, "the fight goes on");
    sim.tick = now + 50;
    dispatch(&mut sim, update()).unwrap();
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.target, Some(2));
    assert!(hero.hp > 20 && hero.hp < hero.max_hp());
}

#[test]
fn hero_duel_hit_resets_regeneration() {
    let mut sim = duel_pair();
    {
        let left = sim.combat.actor_mut(1).unwrap();
        left.opponent = Some(2);
        left.duel_start = Some(Point::new(0, 0, 0));
    }
    {
        let right = sim.combat.actor_mut(2).unwrap();
        right.opponent = Some(1);
        right.duel_start = Some(Point::new(1000, 0, 0));
    }
    let now = sim.tick;
    run(&mut sim, direct_damage(1, 2, 10));
    let right = sim.combat.actor(2).unwrap();
    assert!(right.hp < 500);
    assert_eq!(right.next_regen, now + 500);
}

#[test]
fn direct_duel_hit_does_not_build_revenge_stacks() {
    let mut sim = duel_pair();
    {
        let left = sim.combat.actor_mut(1).unwrap();
        left.opponent = Some(2);
        left.duel_start = Some(Point::new(0, 0, 0));
    }
    {
        let right = sim.combat.actor_mut(2).unwrap();
        right.opponent = Some(1);
        right.duel_start = Some(Point::new(1000, 0, 0));
    }
    apply_effect(&mut sim, 2, 2, "revenge_stack", 1, 1);
    let mut spec = DamageSpec::fixed(10);
    spec.origin = DamageOrigin::Ability {
        action_id: 1,
        key: "test".to_string(),
        hit: 1,
    };
    spec.lifesteal = true;
    run(
        &mut sim,
        Event::Combat(CombatEvent::DamageRequested {
            source: 1,
            target: 2,
            spec,
        }),
    );
    let stacks = sim
        .combat
        .actor(2)
        .unwrap()
        .effects
        .find_by_key("revenge_stack")
        .unwrap()
        .stacks;
    assert_eq!(stacks, 1);
}

#[test]
fn duel_hit_presentation_keeps_the_positive_hero_target() {
    let mut sim = duel_pair();
    for (id, point) in [(1, Point::new(0, 0, 0)), (2, Point::new(1000, 0, 0))] {
        let actor = sim.combat.actor_mut(id).unwrap();
        actor.region = Some("town".to_string());
        actor.duel_start = Some(point);
        actor.duel_ready = 0;
    }
    sim.combat.actor_mut(1).unwrap().opponent = Some(2);
    sim.combat.actor_mut(2).unwrap().opponent = Some(1);
    sim.frame_events.clear();

    run(&mut sim, direct_damage(1, 2, 10));

    let events = sim.frame_events.get("town").unwrap();
    let duel_hit = events
        .iter()
        .find(|event| event.kind == "duel_hit")
        .unwrap();
    assert_eq!(duel_hit.from, 1);
    assert_eq!(duel_hit.to, 2);
    assert!(duel_hit.amount > 0);
}

#[test]
fn hero_action_phases_wait_for_battle_steps() {
    let mut sim = duel();
    sim.tick = 3;
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.abilities.insert(1, "life_fracture_t1".to_string());
        hero.item_uids.insert(1, 99);
    }
    let events = actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 1 },
        1,
        "life_fracture_t1",
        Some(2),
    )
    .unwrap();
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    for event in events {
        engine.enqueue(event);
    }
    drain(&mut sim, &mut engine, 3);
    let action = sim.combat.actor(1).unwrap().action.clone().unwrap();
    assert_eq!(action.commit_tick, 53);
    assert_eq!(action.end_tick, 98);
    assert!(!action.committed);

    sim.tick = 54;
    let names = drain(&mut sim, &mut engine, 54);
    assert!(
        !names.iter().any(|name| *name == "combat.action_committed"),
        "the action committed before the battle step: {names:?}"
    );
    assert!(
        !sim.combat
            .actor(1)
            .unwrap()
            .action
            .as_ref()
            .unwrap()
            .committed
    );

    sim.tick = 55;
    drain(&mut sim, &mut engine, 55);
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.action.as_ref().unwrap().committed);
    assert_eq!(hero.gcd_until, 103);
    assert_eq!(hero.item_cooldowns.get(&99), Some(&853));

    sim.tick = 100;
    let names = drain(&mut sim, &mut engine, 100);
    assert!(
        names.iter().any(|name| name.contains("life_fracture_t1")),
        "the action did not resolve on the battle step: {names:?}"
    );
    assert!(sim.combat.actor(1).unwrap().action.is_none());
    assert!(sim.combat.actor(2).unwrap().hp < 500);
}

#[test]
fn auto_attacks_wait_for_battle_steps() {
    let mut sim = duel();
    sim.combat
        .actor_mut(1)
        .unwrap()
        .abilities
        .insert(0, "auto_attack_longsword_t1".to_string());
    sim.tick = 12;
    sim.combat.actor_mut(1).unwrap().next_attack = 12;
    let event = actions::schedule_auto_attack(&sim, 1, 12).unwrap();
    assert!(matches!(&event, Event::Scheduled { at: 15, .. }));
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(event);
    drain(&mut sim, &mut engine, 12);
    assert!(sim.combat.actor(1).unwrap().action.is_none());

    sim.tick = 15;
    drain(&mut sim, &mut engine, 15);
    assert!(sim.combat.actor(1).unwrap().action.is_some());
}

#[test]
fn guard_cut_t1_applies_its_effect_after_damage() {
    let mut sim = duel();
    start(&mut sim, "guard_cut_t1", 1, 0, 0);
    resolve(&mut sim);
    let target = sim.combat.actor(2).unwrap();
    let guard = target
        .effects
        .entries()
        .iter()
        .find(|effect| effect.effect_id == "guard_cut")
        .unwrap();
    assert_eq!(guard.stacks, 1);
    assert!(target.defense() < 10);
}

#[test]
fn sunward_heals_once_on_slot_one_skill_cast() {
    let mut sim = duel();
    let definition = sim
        .catalogs
        .combat
        .effect("sunward_amulet_t1")
        .unwrap()
        .clone();
    let apply = EffectApply::from_definition(&definition, 1, 1, 1, 1).with_duration_ticks(0);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    sim.combat.actor_mut(1).unwrap().hp = 100;
    start(&mut sim, "rend_t1", 1, 1, 0);
    resolve(&mut sim);
    assert_eq!(sim.combat.actor(1).unwrap().hp, 100 + 10 * 15 / 100);
}

#[test]
fn slot_zero_does_not_trigger_sunward() {
    let mut sim = duel();
    let definition = sim
        .catalogs
        .combat
        .effect("sunward_amulet_t1")
        .unwrap()
        .clone();
    let apply = EffectApply::from_definition(&definition, 1, 1, 1, 1).with_duration_ticks(0);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    sim.combat.actor_mut(1).unwrap().hp = 100;
    start(&mut sim, "auto_attack_longsword_t1", 1, 0, 0);
    resolve(&mut sim);
    assert_eq!(sim.combat.actor(1).unwrap().hp, 100);
}

#[test]
fn effect_instance_is_registered_for_future_ticks() {
    let mut sim = duel();
    let definition = sim.catalogs.combat.effect("burn").unwrap().clone();
    let apply = EffectApply::from_definition(&definition, 1, 2, 1, 1);
    let target = 2;
    let catalog = sim.catalogs.combat.clone();
    let applied = effects::apply(&mut sim.combat, &catalog, sim.tick, apply).unwrap();
    assert!(matches!(
        applied.outcome,
        crate::game::combat::state::effect::ApplyOutcome::Added(_)
    ));
    let effect: &EffectInstance = sim
        .combat
        .actor(target)
        .unwrap()
        .effects
        .entries()
        .first()
        .unwrap();
    assert_ne!(effect.next_tick, 0);
    assert_ne!(effect.expires_tick, 0);
}

#[test]
fn consume_first_matching_prefers_normal_effects_over_carriers() {
    let mut sim = duel();
    let catalog = sim.catalogs.combat.clone();
    let timed = catalog.effect("timed_block").unwrap().clone();
    let mut equipment = EffectApply::from_definition(&timed, 1, 1, 1, 1).with_duration_ticks(0);
    equipment.carrier = true;
    effects::apply(&mut sim.combat, &catalog, sim.tick, equipment).unwrap();
    let counter = catalog.effect("counter_strike").unwrap().clone();
    let normal = EffectApply::from_definition(&counter, 1, 1, 1, 1).with_duration_ticks(0);
    effects::apply(&mut sim.combat, &catalog, sim.tick, normal).unwrap();

    let (consumed, _) = effects::consume_first_matching(&mut sim.combat, &catalog, 1, |effect| {
        effect.effect_id == "timed_block" || effect.effect_id == "counter_strike"
    });
    assert_eq!(consumed.unwrap().effect_id, "counter_strike");
    let actor = sim.combat.actor(1).unwrap();
    assert!(actor.effects.find_by_key("timed_block").is_some());
    assert!(actor.effects.find_by_key("counter_strike").is_none());
}

#[test]
fn consume_matching_orders_normal_effects_before_carriers() {
    let mut sim = duel();
    let catalog = sim.catalogs.combat.clone();
    let timed = catalog.effect("timed_block").unwrap().clone();
    let mut equipment = EffectApply::from_definition(&timed, 1, 1, 1, 1).with_duration_ticks(0);
    equipment.carrier = true;
    let equipment_id = effects::apply(&mut sim.combat, &catalog, sim.tick, equipment)
        .unwrap()
        .outcome
        .id();
    let counter = catalog.effect("counter_strike").unwrap().clone();
    let normal = EffectApply::from_definition(&counter, 1, 1, 1, 1).with_duration_ticks(0);
    let normal_id = effects::apply(&mut sim.combat, &catalog, sim.tick, normal)
        .unwrap()
        .outcome
        .id();

    let events = effects::consume_matching(&mut sim.combat, &catalog, 1, |effect| {
        effect.effect_id == "timed_block" || effect.effect_id == "counter_strike"
    });
    let removed: Vec<u64> = events
        .iter()
        .filter_map(|event| match event {
            Event::Combat(CombatEvent::EffectRemoved { instance, .. }) => Some(*instance),
            _ => None,
        })
        .collect();
    assert_eq!(removed, vec![normal_id, equipment_id]);
}

#[test]
fn action_start_commits_and_resolves_on_its_ticks() {
    let mut sim = duel();
    sim.combat
        .actor_mut(1)
        .unwrap()
        .abilities
        .insert(0, "auto_attack_longsword_t1".to_string());
    let events = actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 0 },
        0,
        "auto_attack_longsword_t1",
        Some(2),
    )
    .unwrap();
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    for event in events {
        engine.enqueue(event);
    }
    drain(&mut sim, &mut engine, 0);
    assert!(sim.combat.actor(1).unwrap().action.is_some());
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);
    sim.tick = 80;
    drain(&mut sim, &mut engine, 80);
    assert!(sim.combat.actor(1).unwrap().action.is_none());
    assert!(sim.combat.actor(2).unwrap().hp < 500);
}

#[test]
fn action_commit_sets_cooldown_and_gcd() {
    let mut sim = duel();
    sim.combat.actor_mut(1).unwrap().item_uids.insert(1, 77);
    let events = actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 1 },
        1,
        "guard_cut_t1",
        Some(2),
    )
    .unwrap();
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    for event in events {
        engine.enqueue(event);
    }
    drain(&mut sim, &mut engine, 0);
    let actor = sim.combat.actor(1).unwrap();
    assert!(actor.gcd_until > 0);
    assert!(actor.item_cooldowns.contains_key(&77));
}

#[test]
fn action_start_rejects_a_second_command() {
    let mut sim = duel();
    actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 0 },
        0,
        "auto_attack_longsword_t1",
        Some(2),
    )
    .unwrap();
    let result = actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 1 },
        1,
        "guard_cut_t1",
        Some(2),
    );
    assert_eq!(result.err(), Some("Action in progress".to_string()));
}

#[test]
fn one_target_request_keeps_swinging_until_cancelled() {
    let mut sim = duel();
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.target = None;
        hero.abilities
            .insert(0, "auto_attack_longsword_t1".to_string());
    }
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    let click = |target| {
        Event::Combat(CombatEvent::TargetRequested {
            conn: None,
            sequence: 0,
            actor: 1,
            target,
            action_id: None,
        })
    };
    let mut starts = Vec::new();
    let mut last = None;
    for tick in 0..=500 {
        sim.tick = tick;
        // Clicking all the time must not add swings.
        if tick == 0 || tick % 20 == 3 {
            engine.enqueue(click(2));
        }
        drain(&mut sim, &mut engine, tick);
        let id = sim.combat.actor(1).unwrap().action.as_ref().map(|a| a.id);
        if id.is_some() && id != last {
            starts.push(tick);
            last = id;
        }
    }
    assert_eq!(starts, [0, 150, 300, 450]);
    engine.enqueue(click(0));
    let hp = sim.combat.actor(2).unwrap().hp;
    for tick in 501..=900 {
        sim.tick = tick;
        drain(&mut sim, &mut engine, tick);
    }
    assert!(sim.combat.actor(1).unwrap().target.is_none());
    assert_eq!(sim.combat.actor(2).unwrap().hp, hp);
}

fn apply_effect(sim: &mut Sim, source: i64, target: i64, key: &str, tier: i32, stacks: i32) -> u64 {
    let definition = sim.catalogs.combat.effect(key).unwrap().clone();
    let apply = EffectApply::from_definition(&definition, source, target, tier, stacks);
    run(
        sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    sim.combat
        .actor(target)
        .unwrap()
        .effects
        .find_by_key(key)
        .unwrap()
        .id
}

fn tick(sim: &mut Sim, target: i64, instance: u64, at: u64) {
    sim.tick = at;
    let monster = sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_monster());
    run(
        sim,
        Event::Combat(CombatEvent::EffectTickDue {
            target,
            instance,
            monster,
        }),
    );
}

fn expire(sim: &mut Sim, target: i64, instance: u64, at: u64) {
    sim.tick = at;
    run(
        sim,
        Event::Combat(CombatEvent::EffectExpireDue {
            target,
            instance,
            monster: false,
        }),
    );
}

fn hit(sim: &mut Sim, source: i64, target: i64, amount: i32) {
    run(
        sim,
        Event::Combat(CombatEvent::DamageRequested {
            source,
            target,
            spec: DamageSpec::fixed(amount),
        }),
    );
}

#[test]
fn effect_values_copy_into_instances_and_scale_by_stack() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "life_decay", 1, 3);
    apply_effect(&mut sim, 1, 1, "iron_will", 1, 3);
    apply_effect(&mut sim, 1, 1, "focus_attack_power", 1, 2);
    apply_effect(&mut sim, 1, 1, "focus_skill_power", 1, 2);
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.max_hp(), 500 * (100 - 24) / 100);
    assert_eq!(hero.hp, hero.max_hp());
    assert_eq!(hero.defense(), 10 * 115 / 100);
    assert_eq!(hero.attack_power(), 10 * 110 / 100);
    assert_eq!(hero.skill_power(), 10 * 110 / 100);
}

#[test]
fn burn_ticks_direct_damage_and_expires() {
    let mut sim = duel();
    let id = apply_effect(&mut sim, 1, 2, "burn", 1, 3);
    tick(&mut sim, 2, id, 100);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 494);
    let burn = sim
        .combat
        .actor(2)
        .unwrap()
        .effects
        .find_by_key("burn")
        .unwrap();
    assert_eq!(burn.stacks, 3);
    expire(&mut sim, 2, id, 500);
    assert!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("burn")
            .is_none()
    );
}

#[test]
fn effect_ticks_and_expiry_wait_for_the_next_battle_step() {
    let mut sim = duel();
    sim.tick = 7;
    let definition = sim.catalogs.combat.effect("burn").unwrap().clone();
    let apply = EffectApply::from_definition(&definition, 1, 2, 1, 3)
        .with_duration_ticks(15)
        .with_period_ticks(10);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::EffectApplyRequested { apply }));
    drain(&mut sim, &mut engine, 7);
    let effect = sim
        .combat
        .actor(2)
        .unwrap()
        .effects
        .find_by_key("burn")
        .unwrap();
    assert_eq!(effect.next_tick, 17);
    assert_eq!(effect.expires_tick, 22);

    sim.tick = 17;
    // The burn also provokes the monster, so its own turns may run here.
    let names = drain(&mut sim, &mut engine, 17);
    assert!(
        names.iter().all(|name| name.starts_with("combat.monster_")),
        "effect ticked before the battle step: {names:?}"
    );
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);

    sim.tick = 20;
    drain(&mut sim, &mut engine, 20);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 494);
    assert_eq!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("burn")
            .unwrap()
            .next_tick,
        30
    );

    // The next dot deadline is past the effect's end, so no third tick fires.
    sim.tick = 25;
    drain(&mut sim, &mut engine, 25);
    assert!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("burn")
            .is_none()
    );
    assert_eq!(sim.combat.actor(2).unwrap().hp, 494);
}

#[test]
fn monster_effects_freeze_while_the_region_battle_is_inactive() {
    let mut sim = sim();
    sim.tick = 5;
    sim.combat.insert_actor(Combatant::new_monster(
        2,
        "dummy",
        "Dummy",
        500,
        0.4,
        Some(Point::new(1000, 0, 0)),
        10,
        10,
        10,
        0,
    ));
    sim.combat.actor_mut(2).unwrap().region = Some("wetlands".to_string());
    add_damage_source(&mut sim, 1, "wetlands");
    let definition = sim.catalogs.combat.effect("burn").unwrap().clone();
    let apply = EffectApply::from_definition(&definition, 1, 2, 1, 3)
        .with_duration_ticks(100)
        .with_period_ticks(10);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::EffectApplyRequested { apply }));
    drain(&mut sim, &mut engine, 5);

    // No session-backed hero is in the wetlands, so Java's Battle.step does
    // not run. The raw deadline passes, but the handler waits for an active
    // step.
    sim.tick = 10;
    drain(&mut sim, &mut engine, 10);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);
    sim.tick = 15;
    drain(&mut sim, &mut engine, 15);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);

    add_active_hero(&mut sim, 1, "wetlands");
    sim.tick = 20;
    drain(&mut sim, &mut engine, 20);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 494);
}

#[test]
fn monster_effect_expiry_freezes_with_the_region_battle() {
    let mut sim = sim();
    sim.tick = 5;
    sim.combat.insert_actor(Combatant::new_monster(
        2,
        "dummy",
        "Dummy",
        500,
        0.4,
        Some(Point::new(1000, 0, 0)),
        10,
        10,
        10,
        0,
    ));
    sim.combat.actor_mut(2).unwrap().region = Some("wetlands".to_string());
    add_damage_source(&mut sim, 1, "wetlands");
    let definition = sim.catalogs.combat.effect("burn").unwrap().clone();
    let apply = EffectApply::from_definition(&definition, 1, 2, 1, 3)
        .with_duration_ticks(15)
        .with_period_ticks(10);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::EffectApplyRequested { apply }));
    drain(&mut sim, &mut engine, 5);
    add_active_hero(&mut sim, 1, "wetlands");
    sim.tick = 15;
    drain(&mut sim, &mut engine, 15);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 494);

    sim.heroes.shift_remove(&1);
    sim.world.despawn(1);
    sim.tick = 20;
    drain(&mut sim, &mut engine, 20);
    assert!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("burn")
            .is_some()
    );

    add_active_hero(&mut sim, 1, "wetlands");
    sim.tick = 25;
    drain(&mut sim, &mut engine, 25);
    assert!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("burn")
            .is_none()
    );
}

#[test]
fn dragon_lair_monster_effects_tick_without_heroes() {
    let mut sim = raid_sim();
    sim.tick = 5;
    sim.combat.insert_actor(Combatant::new_monster(
        2,
        "dummy",
        "Dummy",
        500,
        0.4,
        Some(Point::new(1000, 0, 0)),
        10,
        10,
        10,
        0,
    ));
    sim.combat.actor_mut(2).unwrap().region = Some("dragon_lair".to_string());
    add_damage_source(&mut sim, 1, "dragon_lair");
    let definition = sim.catalogs.combat.effect("burn").unwrap().clone();
    let apply = EffectApply::from_definition(&definition, 1, 2, 1, 3)
        .with_duration_ticks(100)
        .with_period_ticks(10);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::EffectApplyRequested { apply }));
    drain(&mut sim, &mut engine, 5);
    sim.tick = 15;
    drain(&mut sim, &mut engine, 15);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 494);
}

#[test]
fn dead_hero_effects_wait_until_after_the_revive_turn() {
    let mut sim = sim();
    sim.combat.insert_actor(Combatant::new_monster(
        1,
        "dummy",
        "Monster",
        500,
        0.4,
        Some(Point::new(0, 0, 0)),
        10,
        10,
        10,
        0,
    ));
    sim.combat
        .insert_actor(Combatant::new_hero(2, "Two", Some(Point::new(1000, 0, 0))));
    let definition = sim.catalogs.combat.effect("burn").unwrap().clone();
    let apply = EffectApply::from_definition(&definition, 1, 2, 1, 1)
        .with_duration_ticks(100)
        .with_period_ticks(10);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::EffectApplyRequested { apply }));
    drain(&mut sim, &mut engine, 0);
    {
        let fallen = sim.combat.actor_mut(2).unwrap();
        fallen.hp = 0;
        fallen.dead = true;
        fallen.revive_at = 20;
        fallen.next_regen = 1_000;
    }
    engine.enqueue_at(
        20,
        crate::events::scheduled_turn(
            &sim,
            2,
            20,
            crate::events::event::Phase::Simulation,
            Event::Combat(CombatEvent::HeroUpdateDue { actor: 2 }),
        ),
    );
    for at in [10, 15] {
        sim.tick = at;
        drain(&mut sim, &mut engine, at);
        let fallen = sim.combat.actor(2).unwrap();
        assert_eq!(
            fallen.hp, 0,
            "effects ran while the hero was down at tick {at}"
        );
        assert!(fallen.effects.find_by_key("burn").is_some());
    }
    sim.tick = 20;
    drain(&mut sim, &mut engine, 20);
    assert!(!sim.combat.actor(2).unwrap().dead);
    sim.tick = 25;
    drain(&mut sim, &mut engine, 25);
    assert!(
        sim.combat.actor(2).unwrap().hp < sim.combat.actor(2).unwrap().max_hp(),
        "effects did not resume after the revive turn"
    );
}

#[test]
fn sleeping_lair_boss_does_not_tick_effects_before_its_raid_turn() {
    let mut sim = raid_sim();
    raid_hero(&mut sim, 1, Point::new(0, 0, 0));
    raid_monster(&mut sim, 2, "black_dragon", Point::new(1000, 0, 0));
    let definition = sim.catalogs.combat.effect("burn").unwrap().clone();
    let apply = EffectApply::from_definition(&definition, 1, 2, 1, 1)
        .with_duration_ticks(100)
        .with_period_ticks(10);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::EffectApplyRequested { apply }));
    drain(&mut sim, &mut engine, 0);
    let hp = sim.combat.actor(2).unwrap().hp;
    sim.tick = 10;
    drain(&mut sim, &mut engine, 10);
    assert_eq!(sim.combat.actor(2).unwrap().hp, hp);
}

#[test]
fn effect_expiry_runs_before_the_hero_turn() {
    let mut sim = duel();
    let definition = sim.catalogs.combat.effect("aspis_stun").unwrap().clone();
    let apply = EffectApply::from_definition(&definition, 2, 1, 1, 1)
        .with_duration_ticks(15)
        .with_period_ticks(10);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::EffectApplyRequested { apply }));
    drain(&mut sim, &mut engine, 0);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .controlled(&sim.catalogs.combat)
    );

    engine.enqueue_at(
        15,
        crate::events::scheduled_turn(
            &sim,
            1,
            15,
            crate::events::event::Phase::Simulation,
            Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }),
        ),
    );
    sim.tick = 15;
    let names = drain(&mut sim, &mut engine, 15);
    let expire = names
        .iter()
        .position(|name| *name == "combat.effect_expire_due")
        .unwrap();
    let turn = names
        .iter()
        .position(|name| *name == "combat.hero_update_due")
        .unwrap();
    assert!(expire < turn, "the hero acted before expiry: {names:?}");
    assert!(
        !sim.combat
            .actor(1)
            .unwrap()
            .controlled(&sim.catalogs.combat)
    );
}

#[test]
fn each_actors_effect_and_hero_turn_share_one_lane() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "One", Some(Point::new(0, 0, 0))));
    sim.combat
        .insert_actor(Combatant::new_hero(2, "Two", Some(Point::new(1000, 0, 0))));
    let definition = sim.catalogs.combat.effect("burn").unwrap().clone();
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    for (source, target) in [(1, 2), (2, 1)] {
        let apply = EffectApply::from_definition(&definition, source, target, 1, 1)
            .with_duration_ticks(100)
            .with_period_ticks(10);
        engine.enqueue(Event::Combat(CombatEvent::EffectApplyRequested { apply }));
    }
    drain(&mut sim, &mut engine, 0);
    for actor in [1, 2] {
        engine.enqueue_at(
            10,
            crate::events::scheduled_turn(
                &sim,
                actor,
                10,
                crate::events::event::Phase::Simulation,
                Event::Combat(CombatEvent::HeroUpdateDue { actor }),
            ),
        );
    }
    sim.tick = 10;
    let names = drain(&mut sim, &mut engine, 10);
    let ordered: Vec<_> = names
        .into_iter()
        .filter(|name| *name == "combat.effect_tick_due" || *name == "combat.hero_update_due")
        .collect();
    assert_eq!(
        ordered,
        [
            "combat.effect_tick_due",
            "combat.hero_update_due",
            "combat.effect_tick_due",
            "combat.hero_update_due",
        ]
    );
}

#[test]
fn poison_stack_decrements_and_is_depleted() {
    let mut sim = duel();
    let id = apply_effect(&mut sim, 1, 2, "poison_stack", 1, 3);
    tick(&mut sim, 2, id, 100);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 497);
    assert_eq!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("poison_stack")
            .unwrap()
            .stacks,
        2
    );
    tick(&mut sim, 2, id, 200);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 495);
    tick(&mut sim, 2, id, 300);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 494);
    assert!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("poison_stack")
            .is_none()
    );
}

#[test]
fn touch_of_nature_heals_on_each_tick() {
    let mut sim = duel();
    sim.combat.actor_mut(1).unwrap().hp = 100;
    let id = apply_effect(&mut sim, 1, 1, "touch_of_nature", 1, 3);
    tick(&mut sim, 1, id, 100);
    assert_eq!(sim.combat.actor(1).unwrap().hp, 115);
    let effect = sim
        .combat
        .actor(1)
        .unwrap()
        .effects
        .find_by_key("touch_of_nature")
        .unwrap();
    assert_eq!(effect.stacks, 3);
}

#[test]
fn timed_block_reduces_the_hit_and_applies_counter_strike() {
    let mut sim = duel();
    sim.combat.actor_mut(1).unwrap().hp = 100;
    let id = apply_effect(&mut sim, 1, 1, "timed_block", 2, 1);
    hit(&mut sim, 2, 1, 100);
    assert_eq!(sim.combat.actor(1).unwrap().hp, 69);
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.effects.get(id).is_none());
    assert_eq!(hero.effects.find_by_key("counter_strike").unwrap().tier, 1);
}

#[test]
fn counter_strike_boosts_the_next_attack_and_is_consumed() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "counter_strike", 2, 1);
    start(&mut sim, "auto_attack_longsword_t1", 1, 0, 0);
    resolve(&mut sim);
    let with_counter = sim.combat.actor(2).unwrap().hp;
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("counter_strike")
            .is_none()
    );

    let mut plain = duel();
    start(&mut plain, "auto_attack_longsword_t1", 1, 0, 0);
    resolve(&mut plain);
    assert!(with_counter < plain.combat.actor(2).unwrap().hp);
}

#[test]
fn blink_focus_boosts_the_next_skill_but_not_a_basic_attack() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "blink_focus", 1, 1);
    start(&mut sim, "auto_attack_longsword_t1", 1, 0, 0);
    resolve(&mut sim);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("blink_focus")
            .is_some()
    );

    start(&mut sim, "rend_t1", 1, 1, 0);
    resolve(&mut sim);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("blink_focus")
            .is_none()
    );
}

#[test]
fn timed_block_does_not_reduce_its_owner_outgoing_attack() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "timed_block", 2, 1);
    start(&mut sim, "auto_attack_longsword_t1", 1, 0, 0);
    resolve(&mut sim);
    let with_block = sim.combat.actor(2).unwrap().hp;
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("timed_block")
            .is_some()
    );
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("counter_strike")
            .is_none()
    );

    let mut plain = duel();
    start(&mut plain, "auto_attack_longsword_t1", 1, 0, 0);
    resolve(&mut plain);
    assert_eq!(with_block, plain.combat.actor(2).unwrap().hp);
}

#[test]
fn bulwark_shield_does_not_heal_for_the_hit_that_depletes_it() {
    let mut sim = duel();
    sim.combat.actor_mut(1).unwrap().hp = 100;
    let definition = sim
        .catalogs
        .combat
        .effect("bulwark_shield")
        .unwrap()
        .clone();
    let apply = EffectApply::from_definition(&definition, 1, 1, 1, 20)
        .with_value("bulwark_initial_stacks", 20);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    let id = sim
        .combat
        .actor(1)
        .unwrap()
        .effects
        .find_by_key("bulwark_shield")
        .unwrap()
        .id;
    hit(&mut sim, 2, 1, 30);
    assert_eq!(sim.combat.actor(1).unwrap().hp, 91);
    assert!(sim.combat.actor(1).unwrap().effects.get(id).is_none());
}

#[test]
fn revenge_stack_grows_after_a_survived_hit() {
    let mut sim = duel();
    sim.combat.actor_mut(1).unwrap().hp = 100;
    let definition = sim.catalogs.combat.effect("revenge_stack").unwrap().clone();
    let apply =
        EffectApply::from_definition(&definition, 1, 1, 1, 1).with_value("stacks_per_hit", 2);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    assert_eq!(sim.combat.actor(1).unwrap().attack_power(), 12);
    hit(&mut sim, 2, 1, 50);
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.hp, 55);
    assert_eq!(hero.effects.find_by_key("revenge_stack").unwrap().stacks, 3);
    assert_eq!(hero.attack_power(), 16);
}

#[test]
fn lethal_hit_does_not_add_revenge_stack() {
    let mut sim = duel();
    sim.combat.actor_mut(1).unwrap().hp = 10;
    apply_effect(&mut sim, 1, 1, "revenge_stack", 1, 1);
    hit(&mut sim, 2, 1, 50);
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.hp, 0);
    assert!(hero.effects.find_by_key("revenge_stack").is_none());
}

#[test]
fn veilstitch_amulet_grants_speed_stacks_after_a_skill() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "veilstitch_amulet_t2", 2, 1);
    start(&mut sim, "rend_t1", 1, 1, 0);
    resolve(&mut sim);
    let hero = sim.combat.actor(1).unwrap();
    let speed = hero
        .effects
        .find_by_key("veilstitch_skill_speed_t2")
        .unwrap();
    assert_eq!(speed.stacks, 4);
    assert_eq!(hero.combat_speed(), 120);
}

#[test]
fn nullstone_amulet_purges_a_debuff_and_keeps_its_carrier() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "nullstone_amulet_t1", 1, 1);
    apply_effect(&mut sim, 2, 1, "guard_cut", 1, 1);
    assert_eq!(sim.combat.actor(1).unwrap().defense(), 7);
    start(&mut sim, "rend_t1", 1, 1, 0);
    let names = resolve(&mut sim);
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.effects.find_by_key("guard_cut").is_none());
    assert!(hero.effects.find_by_key("nullstone_amulet_t1").is_some());
    assert_eq!(hero.defense(), 10);
    assert_eq!(
        names
            .iter()
            .filter(|name| **name == "combat.accessory_used")
            .count(),
        1
    );
}

#[test]
fn nullstone_amulet_does_not_present_without_a_debuff() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "nullstone_amulet_t1", 1, 1);
    start(&mut sim, "rend_t1", 1, 1, 0);
    let names = resolve(&mut sim);
    assert!(!names.iter().any(|name| *name == "combat.accessory_used"));
}

#[test]
fn disrupt_is_consumed_when_a_cast_completes() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 2, "disrupt", 1, 3);
    assert_eq!(sim.combat.actor(2).unwrap().skill_power(), 8);
    start(&mut sim, "life_fracture_t1", 1, 1, 0);
    run(
        &mut sim,
        Event::Combat(CombatEvent::ActionCommitted {
            actor: 1,
            action_id: 1,
        }),
    );
    let target = sim.combat.actor(2).unwrap();
    assert_eq!(target.effects.find_by_key("disrupt").unwrap().stacks, 2);
    assert_eq!(target.skill_power(), 9);
}

#[test]
fn instant_skill_does_not_consume_disrupt() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 2, "disrupt", 1, 3);
    start(&mut sim, "rend_t1", 1, 1, 0);
    resolve(&mut sim);
    let target = sim.combat.actor(2).unwrap();
    assert_eq!(target.effects.find_by_key("disrupt").unwrap().stacks, 3);
    assert_eq!(target.skill_power(), 8);
}

#[test]
fn stormglass_amulet_adds_a_direct_bonus_after_a_basic_attack() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "stormglass_amulet_t1", 1, 1);
    start(&mut sim, "auto_attack_longsword_t1", 1, 0, 0);
    let names = resolve(&mut sim);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 474);
    let accessory = names
        .iter()
        .position(|name| *name == "combat.accessory_used")
        .unwrap();
    let damage: Vec<usize> = names
        .iter()
        .enumerate()
        .filter_map(|(index, name)| (*name == "combat.damage_requested").then_some(index))
        .collect();
    assert_eq!(damage.len(), 2);
    assert!(damage[0] < accessory);
    assert!(accessory < damage[1]);
    assert_eq!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("measured_swing")
            .unwrap()
            .stacks,
        1
    );
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("stormglass_amulet_t1")
            .is_some()
    );
}

#[test]
fn stormglass_bonus_that_kills_still_runs_the_survived_hook() {
    let mut sim = duel();
    sim.combat.actor_mut(2).unwrap().hp = 24;
    apply_effect(&mut sim, 1, 1, "stormglass_amulet_t1", 1, 1);
    start(&mut sim, "auto_attack_longsword_t1", 1, 0, 0);
    resolve(&mut sim);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 0);
    assert_eq!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("measured_swing")
            .unwrap()
            .stacks,
        1
    );
}

#[test]
fn trident_triggers_stormglass_once_before_the_next_hit() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "stormglass_amulet_t1", 1, 1);
    start(&mut sim, "auto_attack_trident_t1", 1, 0, 0);
    let names = resolve(&mut sim);
    // Each of the three hits counts a third of the attack.
    assert_eq!(sim.combat.actor(2).unwrap().hp, 480);
    let accessory = names
        .iter()
        .position(|name| *name == "combat.accessory_used")
        .unwrap();
    let damage: Vec<usize> = names
        .iter()
        .enumerate()
        .filter_map(|(index, name)| (*name == "combat.damage_requested").then_some(index))
        .collect();
    assert_eq!(damage.len(), 4);
    assert!(damage[0] < accessory);
    assert!(accessory < damage[1]);
}

#[test]
fn ramp_run_adds_a_stack_on_each_tick() {
    let mut sim = duel();
    let id = apply_effect(&mut sim, 1, 1, "ramp_run", 1, 1);
    assert_eq!(sim.combat.actor(1).unwrap().move_speed(), 105);
    tick(&mut sim, 1, id, 50);
    tick(&mut sim, 1, id, 100);
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.effects.find_by_key("ramp_run").unwrap().stacks, 3);
    assert_eq!(hero.move_speed(), 115);
}

#[test]
fn interrupt_guard_vetoes_a_stun_but_not_an_interrupt() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "interrupt_guard", 1, 1);
    let definition = sim.catalogs.combat.effect("bonk_stun").unwrap().clone();
    let stun = EffectApply::from_definition(&definition, 2, 1, 1, 1);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply: stun }),
    );
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("bonk_stun")
            .is_none()
    );
    let _ = actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 1 },
        1,
        "guard_cut_t1",
        Some(2),
    )
    .unwrap();
    let id = sim.combat.actor(1).unwrap().action.as_ref().unwrap().id;
    let _ = actions::interrupt(&mut sim, 1, id, "stun");
    let actor = sim.combat.actor(1).unwrap();
    assert!(actor.action.is_none());
    assert_eq!(actor.message, "Interrupted");
}

#[test]
fn a_stun_does_not_cancel_a_hero_cast() {
    let mut sim = duel();
    let _ = actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 1 },
        1,
        "impale_t1",
        Some(2),
    )
    .unwrap();
    let action_id = sim.combat.actor(1).unwrap().action.as_ref().unwrap().id;
    apply_effect(&mut sim, 1, 1, "aspis_stun", 1, 1);
    assert_eq!(
        sim.combat
            .actor(1)
            .unwrap()
            .action
            .as_ref()
            .map(|action| action.id),
        Some(action_id)
    );
    sim.tick = 5;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }),
    );
    assert_eq!(
        sim.combat
            .actor(1)
            .unwrap()
            .action
            .as_ref()
            .map(|action| action.id),
        Some(action_id)
    );
}

#[test]
fn bonk_does_not_treat_a_basic_attack_as_a_cast() {
    let mut sim = duel_pair();
    for (actor, point) in [(1, Point::new(0, 0, 0)), (2, Point::new(1000, 0, 0))] {
        let entry = sim.combat.actor_mut(actor).unwrap();
        entry.duel_start = Some(point);
    }
    sim.combat.actor_mut(1).unwrap().opponent = Some(2);
    sim.combat.actor_mut(2).unwrap().opponent = Some(1);
    sim.combat.actor_mut(1).unwrap().target = Some(2);
    sim.combat.actor_mut(2).unwrap().target = Some(1);
    actions::start(
        &mut sim,
        2,
        ActionSource::Equipment { slot: 0 },
        0,
        "auto_attack_longsword_t1",
        Some(1),
    )
    .unwrap();
    let target_action = sim.combat.actor(2).unwrap().action.as_ref().unwrap().id;
    start(&mut sim, "bonk_t1", 1, 1, 0);
    let _ = resolve(&mut sim);
    let target = sim.combat.actor(2).unwrap();
    assert_eq!(
        target.action.as_ref().map(|action| action.id),
        Some(target_action)
    );
    assert!(target.effects.find_by_key("bonk_stun").is_none());
    assert!(target.effects.find_by_key("silenced").is_none());
}

#[test]
fn bonk_interrupts_a_target_cast_bar() {
    let mut sim = duel_pair();
    for (actor, point) in [(1, Point::new(0, 0, 0)), (2, Point::new(1000, 0, 0))] {
        let entry = sim.combat.actor_mut(actor).unwrap();
        entry.duel_start = Some(point);
    }
    sim.combat.actor_mut(1).unwrap().opponent = Some(2);
    sim.combat.actor_mut(2).unwrap().opponent = Some(1);
    sim.combat.actor_mut(1).unwrap().target = Some(2);
    sim.combat.actor_mut(2).unwrap().target = Some(1);
    actions::start(
        &mut sim,
        2,
        ActionSource::Equipment { slot: 1 },
        1,
        "impale_t1",
        Some(1),
    )
    .unwrap();
    start(&mut sim, "bonk_t1", 1, 1, 0);
    let _ = resolve(&mut sim);
    let target = sim.combat.actor(2).unwrap();
    assert!(target.action.is_none());
    assert!(target.effects.find_by_key("bonk_stun").is_some());
    assert!(target.effects.find_by_key("silenced").is_some());
}

#[test]
fn entangling_roots_chills_the_target_and_regenerates_the_caster() {
    let mut sim = duel();
    start(&mut sim, "dstaff_entangling_roots_t1", 1, 1, 0);
    let _ = resolve(&mut sim);
    let target = sim.combat.actor(2).unwrap();
    assert!(target.effects.find_by_key("chilled").is_some());
    assert!(target.effects.find_by_key("nature_root").is_none());
    let caster = sim.combat.actor(1).unwrap();
    assert!(caster.effects.find_by_key("druid_regen").is_some());
}

#[test]
fn entangling_roots_removes_every_chilled_instance() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 2, "chilled", 1, 1);
    apply_effect(&mut sim, 99, 2, "chilled", 1, 1);
    let target = sim.combat.actor(2).unwrap();
    assert_eq!(
        target
            .effects
            .entries()
            .iter()
            .filter(|effect| effect.effect_id == "chilled")
            .count(),
        2
    );
    start(&mut sim, "dstaff_entangling_roots_t1", 1, 1, 0);
    let _ = resolve(&mut sim);
    let target = sim.combat.actor(2).unwrap();
    assert!(
        target
            .effects
            .entries()
            .iter()
            .all(|effect| effect.effect_id != "chilled")
    );
    assert!(target.effects.find_by_key("nature_root").is_some());
}

#[test]
fn iron_will_guard_halves_a_stun_and_consumes_itself() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "iron_will_cc_guard", 1, 1);
    let definition = sim.catalogs.combat.effect("aspis_stun").unwrap().clone();
    let stun = EffectApply::from_definition(&definition, 2, 1, 1, 1);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply: stun }),
    );
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.effects.find_by_key("iron_will_cc_guard").is_none());
    assert_eq!(
        hero.effects.find_by_key("aspis_stun").unwrap().expires_tick,
        crate::game::combat::core::time::duration_ticks(
            crate::game::combat::effects::get("aspis_stun")
                .unwrap()
                .duration_ms()
        ) / 2
    );
}

#[test]
fn aspis_queues_knockback_and_stun_after_damage() {
    let mut sim = duel();
    sim.combat.actor_mut(2).unwrap().hp = 1;
    start(&mut sim, "aspis_shield_slam_t1", 1, 1, 0);
    let names = resolve(&mut sim);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 0);
    let damage = names
        .iter()
        .position(|name| *name == "combat.damage_requested")
        .unwrap();
    let knockback = names
        .iter()
        .position(|name| *name == "combat.knockback_requested")
        .unwrap();
    let stun = names
        .iter()
        .position(|name| *name == "combat.effect_apply_requested")
        .unwrap();
    assert!(damage < knockback);
    assert!(knockback < stun);
}

#[test]
fn silenced_blocks_skill_start_but_not_a_basic_attack() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "silenced", 1, 1);
    let skill = actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 1 },
        1,
        "guard_cut_t1",
        Some(2),
    );
    assert_eq!(skill.err(), Some("Silenced".to_string()));
    actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 0 },
        0,
        "auto_attack_longsword_t1",
        Some(2),
    )
    .unwrap();
}

#[test]
fn monster_innate_attack_uses_private_power_and_timing() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bee", Point::new(1000, 0, 0));
    let now = sim.tick;
    let (action, mut engine) = start_monster_action(&mut sim, 2, 0, "needle_dive_t1");
    assert_eq!(action.resolve_tick, now + 45);
    assert_eq!(sim.combat.actor(2).unwrap().next_attack, now + 180);
    let second = actions::start(
        &mut sim,
        2,
        ActionSource::Monster,
        0,
        "needle_dive_t1",
        Some(1),
    );
    assert_eq!(second.err(), Some("Action in progress".to_string()));
    sim.tick = action.resolve_tick;
    engine.drain(sim.tick, &mut |event| dispatch(&mut sim, event));
    assert_eq!(sim.combat.actor(1).unwrap().hp, 500 - 17);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 32);
}

#[test]
fn monster_skill_damage_consumes_timed_block() {
    let mut blocked = sim();
    blocked
        .combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut blocked, 2, "cindermaw", Point::new(1000, 0, 0));
    apply_effect(&mut blocked, 1, 1, "timed_block", 2, 1);
    let (action, mut engine) = start_monster_action(&mut blocked, 2, 1, "bonk_t5");
    blocked.tick = action.resolve_tick;
    engine.drain(blocked.tick, &mut |event| dispatch(&mut blocked, event));
    let hero = blocked.combat.actor(1).unwrap();
    assert!(hero.effects.find_by_key("timed_block").is_none());
    assert!(hero.effects.find_by_key("counter_strike").is_some());

    let mut plain = sim();
    plain
        .combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut plain, 2, "cindermaw", Point::new(1000, 0, 0));
    let (action, mut engine) = start_monster_action(&mut plain, 2, 1, "bonk_t5");
    plain.tick = action.resolve_tick;
    engine.drain(plain.tick, &mut |event| dispatch(&mut plain, event));
    assert!(blocked.combat.actor(1).unwrap().hp > plain.combat.actor(1).unwrap().hp);
}

#[test]
fn monster_stun_cancels_the_pending_impact_on_the_next_turn() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bee", Point::new(1000, 0, 0));
    let (action, _engine) = start_monster_action(&mut sim, 2, 0, "needle_dive_t1");
    sim.tick = 10;
    let stun = sim.catalogs.combat.effect("bonk_stun").unwrap().clone();
    let apply = EffectApply::from_definition(&stun, 1, 2, 1, 1).with_duration_ticks(1000);
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    assert!(sim.combat.actor(2).unwrap().action.is_some());

    sim.tick = 15;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterThinkDue {
            actor: 2,
            target: Some(1),
        }),
    );
    assert!(sim.combat.actor(2).unwrap().action.is_none());
    assert_eq!(sim.combat.actor(1).unwrap().hp, 500);

    sim.tick = action.resolve_tick;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterActionResolved {
            actor: 2,
            action_id: action.id,
        }),
    );
    assert_eq!(sim.combat.actor(1).unwrap().hp, 500);
}

#[test]
fn clearing_a_monster_windup_drops_the_action_without_interrupt_events() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 50, "bee", Point::new(1000, 0, 0));
    let (_action, _engine) = start_monster_action(&mut sim, 50, 0, "needle_dive_t1");
    sim.combat.actor_mut(50).unwrap().region = Some("town".to_string());
    assert!(sim.combat.actor(50).unwrap().action.is_some());
    sim.frame_events.clear();

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterWindupCleared {
            source: 1,
            target: 50,
            key: "bonk_t1".to_string(),
            winding: true,
        }),
    );

    assert!(sim.combat.actor(50).unwrap().action.is_none());
    let events = sim.frame_events.get("town").cloned().unwrap_or_default();
    assert!(events.iter().any(|event| event.kind == "broken"));
    assert!(!events.iter().any(|event| event.kind == "interrupted"));
    assert!(!events.iter().any(|event| event.kind == "cancel"));
}

#[test]
fn clearing_a_boss_windup_keeps_the_dragon_action() {
    let mut sim = raid_sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    raid_monster(&mut sim, 50, "black_dragon", Point::new(1000, 0, 0));
    let action = ActionState::new(
        1,
        50,
        ActionSource::Monster,
        1,
        "needle_dive_t1".to_string(),
        1,
        Some(1),
        0,
        sim.tick,
        0,
        sim.tick,
        sim.tick + 50,
    );
    sim.combat.actor_mut(50).unwrap().action = Some(action);
    sim.combat.actor_mut(50).unwrap().region = Some("dragon_lair".to_string());
    sim.frame_events.clear();

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterWindupCleared {
            source: 1,
            target: 50,
            key: "bonk_t1".to_string(),
            winding: true,
        }),
    );

    assert!(sim.combat.actor(50).unwrap().action.is_some());
    assert!(sim.frame_events.is_empty());
}

#[test]
fn dead_monster_does_not_resolve_its_pending_action() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bee", Point::new(1000, 0, 0));
    let (action, _engine) = start_monster_action(&mut sim, 2, 0, "needle_dive_t1");
    {
        let monster = sim.combat.actor_mut(2).unwrap();
        monster.hp = 0;
        monster.dead = true;
    }
    sim.tick = action.resolve_tick;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterActionResolved {
            actor: 2,
            action_id: action.id,
        }),
    );
    assert_eq!(sim.combat.actor(1).unwrap().hp, 500);
    assert!(sim.combat.actor(2).unwrap().action.is_none());
}

#[test]
fn orivane_telegraphs_the_second_hit_and_allows_escape() {
    let mut sim = sim();
    for (id, x) in [(1, 0), (3, 5000), (4, 10000)] {
        sim.combat
            .insert_actor(Combatant::new_hero(id, "Scout", Some(Point::new(x, 0, 0))));
    }
    spawn_monster(&mut sim, 2, "orivane", Point::new(1000, 0, 0));
    let now = sim.tick;
    let (first, mut engine) = start_monster_action(&mut sim, 2, 0, "orivane_t6");
    assert_eq!(first.resolve_tick, now + 100);
    sim.tick = first.resolve_tick;
    engine.drain(sim.tick, &mut |event| dispatch(&mut sim, event));
    let after_snap = sim.combat.actor(1).unwrap().hp;
    assert!(after_snap < 500);
    assert_eq!(sim.combat.actor(3).unwrap().hp, 500);

    sim.tick = now + 340;
    let (second, mut engine) = start_monster_action(&mut sim, 2, 0, "orivane_t6");
    assert!(sim.combat.actor(2).unwrap().nova_active());
    assert_eq!(second.resolve_tick, sim.tick + 220);
    sim.tick = second.resolve_tick;
    engine.drain(sim.tick, &mut |event| dispatch(&mut sim, event));
    assert!(sim.combat.actor(1).unwrap().hp < after_snap);
    assert!(sim.combat.actor(3).unwrap().hp < 500);
    assert_eq!(sim.combat.actor(4).unwrap().hp, 500);

    sim.tick = now + 680;
    sim.combat.actor_mut(2).unwrap().hp = 925;
    let (third, _) = start_monster_action(&mut sim, 2, 0, "orivane_t6");
    assert!(!sim.combat.actor(2).unwrap().nova_active());
    assert_eq!(third.resolve_tick, sim.tick + 80);
}

#[test]
fn monster_second_attack_uses_nova_power() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "veyl", Point::new(1000, 0, 0));
    let (first, _) = start_monster_action(&mut sim, 2, 0, "veyl_t6");
    assert!(!sim.combat.actor(2).unwrap().nova_active());
    assert!(first.resolve_tick > sim.tick);
    {
        let actor = sim.combat.actor_mut(2).unwrap();
        actor.action = None;
        actor.next_attack = 0;
    }
    let now = sim.tick;
    let (second, mut engine) = start_monster_action(&mut sim, 2, 0, "veyl_t6");
    assert!(sim.combat.actor(2).unwrap().nova_active());
    assert_eq!(second.resolve_tick, now + 200);
    sim.tick = second.resolve_tick;
    engine.drain(sim.tick, &mut |event| dispatch(&mut sim, event));
    assert_eq!(sim.combat.actor(1).unwrap().hp, 500 - 224 * 100 / 110);
}

#[test]
fn collector_heals_on_a_monster_attack_and_uses_enraged_windup() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "veyl", Point::new(1000, 0, 0));
    sim.combat.actor_mut(2).unwrap().hp = 1000;
    let now = sim.tick;
    let (action, mut engine) = start_monster_action(&mut sim, 2, 0, "veyl_t6");
    assert_eq!(action.resolve_tick, now + 110);
    sim.tick = action.resolve_tick;
    engine.drain(sim.tick, &mut |event| dispatch(&mut sim, event));
    assert_eq!(sim.combat.actor(1).unwrap().hp, 500 - 92);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 1000 + 46);
}

#[test]
fn monster_on_hit_applies_its_effect_and_does_not_lifesteal() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bilewraith", Point::new(1000, 0, 0));
    sim.combat.actor_mut(2).unwrap().hp = 50;
    let (action, mut engine) = start_monster_action(&mut sim, 2, 0, "bilewraith_t2");
    sim.tick = action.resolve_tick;
    engine.drain(sim.tick, &mut |event| dispatch(&mut sim, event));
    let monster = sim.combat.actor(2).unwrap();
    assert_eq!(monster.hp, 50);
    let poison = sim
        .combat
        .actor(1)
        .unwrap()
        .effects
        .find_by_key("poison_stack")
        .unwrap();
    assert_eq!(poison.stacks, 3);
    assert_eq!(poison.source, 2);
}

#[test]
fn ward_clamps_damage_and_tracks_the_contract_owner() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    sim.combat
        .insert_actor(Combatant::new_hero(3, "Ally", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "veyl", Point::new(1000, 0, 0));
    let _ = run(&mut sim, direct_damage(1, 2, 3000));
    assert_eq!(sim.combat.actor(2).unwrap().hp, 2600);
    let (owner, end_tick, seals) = ward(sim.combat.actor(2).unwrap()).unwrap();
    assert_eq!(owner, 1);
    assert_eq!(seals, 0);
    assert!(end_tick > sim.tick);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .message
            .contains("Blood contract")
    );

    let _ = run(&mut sim, direct_damage(3, 2, 1000));
    assert_eq!(sim.combat.actor(2).unwrap().hp, 2600 - 1000 * 100 / 136);
    let (owner, _end_tick, seals) = ward(sim.combat.actor(2).unwrap()).unwrap();
    assert_eq!(owner, 0);
    assert_eq!(seals, 1);
    assert!(
        sim.combat
            .actor(3)
            .unwrap()
            .message
            .contains("Contract voided")
    );
}

#[test]
fn non_direct_damage_is_discarded_at_the_ward_threshold() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "veyl", Point::new(1000, 0, 0));
    let _ = run(&mut sim, damage_without_direct(1, 2, 3000));
    assert_eq!(sim.combat.actor(2).unwrap().hp, 3900);
    let (owner, _end_tick, seals) = ward(sim.combat.actor(2).unwrap()).unwrap();
    assert_eq!(owner, 0);
    assert_eq!(seals, 0);
}

#[test]
fn ossivar_seals_the_attacker_in_bone_prison() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "ossivar", Point::new(1000, 0, 0));
    let _ = run(&mut sim, direct_damage(1, 2, 2500));
    assert_eq!(sim.combat.actor(2).unwrap().hp, 2133);
    let (target, end_tick, seals) = prison(sim.combat.actor(2).unwrap()).unwrap();
    assert_eq!(target, 1);
    assert_eq!(seals, 0);
    assert!(end_tick > sim.tick);
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.effects.find_by_key("bone_prison").is_some());
    assert!(hero.message.contains("Bone prison"));
}

#[test]
fn bone_prison_expires_and_restores_ossivar() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "ossivar", Point::new(1000, 0, 0));
    let _ = run(&mut sim, direct_damage(1, 2, 2500));
    let end_tick = prison(sim.combat.actor(2).unwrap()).unwrap().1;
    sim.tick = end_tick;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterUpdateDue { actor: 2 }),
    );
    assert_eq!(sim.combat.actor(2).unwrap().hp, 3200);
    assert_eq!(prison(sim.combat.actor(2).unwrap()).unwrap().0, 0);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("bone_prison")
            .is_none()
    );
    assert!(sim.combat.actor(1).unwrap().message.contains("prison held"));
}

#[test]
fn monster_ward_expires_and_restores_health() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "veyl", Point::new(1000, 0, 0));
    let _ = run(&mut sim, direct_damage(1, 2, 3000));
    let end_tick = ward(sim.combat.actor(2).unwrap()).unwrap().1;
    sim.tick = end_tick;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterUpdateDue { actor: 2 }),
    );
    assert_eq!(sim.combat.actor(2).unwrap().hp, 3900);
    let (owner, _end_tick, seals) = ward(sim.combat.actor(2).unwrap()).unwrap();
    assert_eq!(owner, 0);
    assert_eq!(seals, 0);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .message
            .contains("Veyl collected")
    );
}

#[test]
fn monster_update_heals_on_the_regen_cadence() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "cindermaw", Point::new(1000, 0, 0));
    sim.combat.actor_mut(2).unwrap().hp = 100;
    let start = sim.tick;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterUpdateDue { actor: 2 }),
    );
    assert_eq!(sim.combat.actor(2).unwrap().hp, 100);
    sim.combat.actor_mut(2).unwrap().target = None;
    sim.tick = start + 500;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterUpdateDue { actor: 2 }),
    );
    assert_eq!(sim.combat.actor(2).unwrap().hp, 108);
    sim.tick = start + 600;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterUpdateDue { actor: 2 }),
    );
    assert_eq!(sim.combat.actor(2).unwrap().hp, 116);
}

#[test]
fn direct_damage_pulls_an_idle_monster_onto_its_attacker() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    sim.combat
        .insert_actor(Combatant::new_hero(3, "Ally", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "veyl", Point::new(1000, 0, 0));
    sim.combat.actor_mut(2).unwrap().target = None;
    let _ = run(&mut sim, direct_damage(1, 2, 100));
    assert_eq!(sim.combat.actor(2).unwrap().target, Some(1));

    sim.combat.actor_mut(2).unwrap().target = Some(3);
    let _ = run(&mut sim, direct_damage(1, 2, 100));
    assert_eq!(sim.combat.actor(2).unwrap().target, Some(3));

    sim.combat.actor_mut(2).unwrap().target = None;
    sim.combat.actor_mut(2).unwrap().set_recovering(true);
    let _ = super::monster_aggro::retaliate(&mut sim, 2, 1);
    assert_eq!(sim.combat.actor(2).unwrap().target, Some(1));
    assert!(!sim.combat.actor(2).unwrap().recovering());
}

#[test]
fn non_direct_damage_pulls_an_idle_monster_onto_its_attacker() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bee", Point::new(1000, 0, 0));
    sim.combat.actor_mut(2).unwrap().target = None;
    let _ = run(&mut sim, damage_without_direct(1, 2, 1));
    assert_eq!(sim.combat.actor(2).unwrap().target, Some(1));
}

#[test]
fn a_debuff_pulls_an_idle_monster_onto_its_caster() {
    for effect in ["chilled", "silenced", "poison_stack"] {
        let mut sim = sim();
        for id in [1, 3] {
            sim.combat
                .insert_actor(Combatant::new_hero(id, "Hero", Some(Point::new(0, 0, 0))));
        }
        spawn_monster(&mut sim, 2, "bee", Point::new(1000, 0, 0));
        sim.combat.actor_mut(2).unwrap().target = None;
        let definition = sim.catalogs.combat.effect(effect).unwrap().clone();
        let debuff = |source, target| {
            Event::Combat(CombatEvent::EffectApplyRequested {
                apply: EffectApply::from_definition(&definition, source, target, 1, 1)
                    .with_duration_ticks(500),
            })
        };
        // Effects a monster puts on itself do not provoke it.
        let _ = run(&mut sim, debuff(2, 2));
        assert_eq!(sim.combat.actor(2).unwrap().target, None, "{effect}");

        let hp = sim.combat.actor(2).unwrap().hp;
        let _ = run(&mut sim, debuff(1, 2));
        assert_eq!(sim.combat.actor(2).unwrap().target, Some(1), "{effect}");
        assert_eq!(sim.combat.actor(2).unwrap().hp, hp, "{effect}");

        // Another hero's debuff does not steal a monster that is fighting.
        let _ = run(&mut sim, debuff(3, 2));
        assert_eq!(sim.combat.actor(2).unwrap().target, Some(1), "{effect}");
    }
}

#[test]
fn monster_aggro_ignores_stealth() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Far", Some(Point::new(5000, 0, 0))));
    sim.combat
        .insert_actor(Combatant::new_hero(3, "Near", Some(Point::new(2000, 0, 0))));
    spawn_monster(&mut sim, 2, "veyl", Point::new(0, 0, 0));
    sim.combat.actor_mut(2).unwrap().target = None;
    sim.combat.actor_mut(2).unwrap().aggro_radius = 10_000.0;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 2 }),
    );
    assert_eq!(sim.combat.actor(2).unwrap().target, Some(3));

    let stealth = sim.catalogs.combat.effect("stealth").unwrap().clone();
    let apply = EffectApply::from_definition(&stealth, 1, 3, 1, 1).with_duration_ticks(500);
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    sim.combat.actor_mut(2).unwrap().target = None;
    sim.tick = 30;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 2 }),
    );
    assert_eq!(sim.combat.actor(2).unwrap().target, Some(3));
}

fn point_between(sim: &mut Sim, home: Point, min: f64, max: f64) -> Point {
    let map = sim.world.map("town").unwrap();
    let candidates: Vec<_> = map
        .reachable_ground()
        .into_iter()
        .filter(|point| map.unique_surface(point.horizontal()) >= 0)
        .filter(|point| {
            let distance = crate::game::combat::core::geometry::distance(home, *point);
            distance > min && distance < max
        })
        .collect();
    candidates
        .into_iter()
        .find(|point| sim.world.monster_route("town", home, *point).is_some())
        .unwrap()
}

fn home_point(sim: &Sim) -> Point {
    let map = sim.world.map("town").unwrap();
    map.point(map.nearest(map.spawn(), 750, 500))
}

#[test]
fn tick_zero_starts_the_monster_population() {
    let mut sim = sim();
    assert_eq!(sim.monsters.slots_for("wetlands"), 61);
    let names = run(&mut sim, Event::Tick(TickEvent::Tick { tick: 0 }));
    assert!(names.contains(&"combat.monster_population_due"));
    assert!(names.contains(&"combat.monster_spawn"));
    assert_eq!(sim.monsters.alive_for("wetlands"), 61);
    let monsters = sim
        .combat
        .actors
        .values()
        .filter(|actor| actor.is_monster() && actor.region.as_deref() == Some("wetlands"))
        .count();
    assert_eq!(monsters, 61);
}

#[test]
fn monster_decisions_wait_for_their_thirty_tick_cadence() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(20, 0, 0))));
    spawn_monster(&mut sim, 2, "veyl", Point::new(0, 0, 0));
    sim.combat.actor_mut(2).unwrap().target = None;
    sim.combat.actor_mut(2).unwrap().aggro_radius = 10_000.0;

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 2 }),
    );
    assert_eq!(sim.combat.actor(2).unwrap().target, Some(1));

    sim.tick = 10;
    sim.combat.actor_mut(2).unwrap().target = None;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 2 }),
    );
    assert_eq!(sim.combat.actor(2).unwrap().target, None);

    sim.tick = 30;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 2 }),
    );
    assert_eq!(sim.combat.actor(2).unwrap().target, Some(1));
}

#[test]
fn stale_monster_think_hint_does_not_start_without_a_target() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bee", Point::new(0, 0, 0));
    sim.combat.actor_mut(2).unwrap().target = None;
    sim.tick = 5;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterThinkDue {
            actor: 2,
            target: Some(1),
        }),
    );
    assert!(sim.combat.actor(2).unwrap().action.is_none());
    assert_eq!(sim.combat.actor(1).unwrap().hp, 500);

    sim.combat.actor_mut(2).unwrap().target = Some(1);
    sim.tick = 10;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterThinkDue {
            actor: 2,
            target: None,
        }),
    );
    assert!(sim.combat.actor(2).unwrap().action.is_some());
}

#[test]
fn monster_actions_start_only_on_the_five_tick_turn() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bee", Point::new(0, 0, 0));
    sim.tick = 1;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterThinkDue {
            actor: 2,
            target: Some(1),
        }),
    );
    assert!(sim.combat.actor(2).unwrap().action.is_none());

    sim.tick = 5;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterThinkDue {
            actor: 2,
            target: Some(1),
        }),
    );
    assert!(sim.combat.actor(2).unwrap().action.is_some());
}

#[test]
fn old_monster_think_events_do_not_add_chains() {
    let mut sim = sim();
    spawn_monster(&mut sim, 2, "bee", Point::new(0, 0, 0));
    sim.combat.actor_mut(2).unwrap().target = None;
    let _ = crate::events::schedule_monster_think(&mut sim, 2, 5, None);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue_at(
        5,
        Event::Combat(CombatEvent::MonsterThinkDue {
            actor: 2,
            target: None,
        }),
    );
    engine.enqueue_at(
        10,
        Event::Combat(CombatEvent::MonsterThinkDue {
            actor: 2,
            target: None,
        }),
    );

    sim.tick = 5;
    engine.drain(5, &mut |event| dispatch(&mut sim, event));
    sim.tick = 10;
    engine.drain(10, &mut |event| dispatch(&mut sim, event));

    assert_eq!(crate::events::monster_think_due(&sim, 2), Some(15));
    assert_eq!(engine.pending(), 1);
}

#[test]
fn monster_hold_lasts_six_ticks_after_a_pending_impact() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bee", Point::new(0, 0, 0));
    let _ = start_monster_action(&mut sim, 2, 0, "needle_dive_t1");

    sim.tick = 10;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterRegenDue { actor: 2 }),
    );
    let hold = sim
        .combat
        .actor(2)
        .unwrap()
        .memory
        .iter()
        .find_map(|memory| match memory {
            MonsterMemory::Timer { key, due_tick } if key == "hold" => Some(*due_tick),
            _ => None,
        });
    assert_eq!(hold, Some(16));
}

#[test]
fn monster_chases_a_visible_target_through_the_event_loop() {
    let mut sim = sim();
    let map = sim.world.map("town").unwrap();
    let home = map.point(map.nearest(map.spawn(), 750, 500));
    let candidates: Vec<_> = map
        .reachable_ground()
        .into_iter()
        .filter(|point| map.unique_surface(point.horizontal()) >= 0)
        .filter(|point| {
            let distance = crate::game::combat::core::geometry::distance(home, *point);
            distance > 5.0 && distance < 20.0
        })
        .collect();
    let target = candidates
        .into_iter()
        .find(|point| sim.world.monster_route("town", home, *point).is_some())
        .unwrap();
    let mut hero = Combatant::new_hero(1, "Hero", Some(target));
    hero.region = Some("town".to_string());
    sim.combat.insert_actor(hero);
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterSpawn {
            actor: 50,
            species: "bee".to_string(),
            region: "town".to_string(),
            point: home,
            aggro: 200.0,
            leash: 500.0,
            wander: 0.0,
            arena_match: None,
        }),
    );
    assert_eq!(sim.combat.actor(50).unwrap().target, None);

    sim.tick = 11;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    assert_eq!(sim.combat.actor(50).unwrap().target, Some(1));
    {
        let actor = sim.combat.actor(50).unwrap();
        let movement = actor.movement.as_ref().unwrap();
        assert!(movement.is_moving());
        assert_eq!(movement.goal(), Some(target));
    }

    let before = sim.combat.actor(50).unwrap().point;
    for _ in 0..10 {
        sim.tick += 1;
        let _ = run(
            &mut sim,
            Event::Combat(CombatEvent::MonsterMoveDue { actor: 50 }),
        );
    }
    let after = sim.combat.actor(50).unwrap().point;
    assert_ne!(before, after);
}

#[test]
fn bosses_resume_attacking_after_retreat() {
    for species in [
        "vesperion",
        "prismarch",
        "rimefang",
        "azure_dragon",
        "eclipse_seraph",
        "orivane",
        "kharoz",
        "ossivar",
        "veyl",
        "vorrakh",
        "black_dragon",
    ] {
        for long in [false, true] {
            check_boss_pursuit(species, long);
        }
    }
}

fn check_boss_pursuit(species: &str, long: bool) {
    // Use the same clear lane for every boss so that timing and reach are
    // isolated from spawn layout. Move during the first windup.
    let mut sim = sim_with_regions(&["town"]);
    add_active_hero(&mut sim, 1, "town");
    let map = sim.world.map("town").unwrap();
    let home = map
        .reachable_ground()
        .into_iter()
        .find(|p| (0..=28).all(|i| map.surface(Point::new(p.x + i * 500, p.y, p.height), 0) >= 0))
        .unwrap();
    let start = Point::new(home.x + 1000, home.y, home.height);
    let reach = sim.catalogs.combat.monster(species).unwrap().reach;
    // The short case strands Vesperion 1.18m into his chase on the old
    // server. The long case takes the hero well outside initial aggro.
    let offset = if long {
        14_000
    } else {
        ((reach * 2.0).floor() as i32) * 500 + 1000
    };
    let goal = Point::new(home.x + offset, home.y, home.height);
    assert!(sim.world.teleport_point(1, start, 0));
    let mut hero = Combatant::new_hero(1, "Hero", Some(start));
    hero.region = Some("town".to_string());
    sim.combat.insert_actor(hero);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::MonsterSpawn {
        actor: 50,
        species: species.to_string(),
        region: "town".to_string(),
        point: home,
        aggro: 6.0,
        leash: 22.0,
        wander: 0.0,
        arena_match: None,
    }));
    let mut first_cooldown = 0;
    for tick in 0..=1600 {
        sim.tick = tick;
        sim.now_ms += 10;
        if tick == 30 {
            first_cooldown = sim.combat.actor(50).unwrap().next_attack;
            assert!(first_cooldown > tick, "{species} never opened");
            assert_eq!(
                sim.world.move_to(1, goal.horizontal(), tick as i64),
                WorldResult::Accepted
            );
        }
        sim.world.advance(1, tick as i64);
        let hp = sim.combat.actor(1).unwrap().hp;
        drain(&mut sim, &mut engine, tick);
        let boss = sim.combat.actor(50).unwrap();
        if tick >= 30 {
            assert_eq!(boss.target, Some(1), "{species} lost target at {tick}");
        }
        if tick > first_cooldown
            && boss.point != Some(home)
            && sim.world.snapshot(1).unwrap().position == goal
            && sim.combat.actor(1).unwrap().hp < hp
        {
            return;
        }
    }
    panic!("{species} failed to follow and deal fresh damage at {offset} mm");
}

#[test]
fn boss_reacquires_after_disengaging_mid_windup() {
    let mut sim = sim();
    let home = Point::new(0, 0, 0);
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(1000, 0, 0))));
    spawn_monster(&mut sim, 2, "vesperion", home);
    let boss = sim.combat.actor_mut(2).unwrap();
    boss.home = Some(home);
    boss.leash = 22.0;
    boss.aggro_radius = 8.0;
    let (_, mut engine) = start_monster_action(&mut sim, 2, 0, "vesperion_t6");

    // Lose the first target before the hold tick. Another hero walks up
    // without hitting the boss, so retaliation cannot restart its turns.
    sim.combat.actor_mut(1).unwrap().hp = 0;
    engine.enqueue(Event::Combat(CombatEvent::MonsterDecideDue { actor: 2 }));
    drain(&mut sim, &mut engine, 0);
    assert!(sim.combat.actor(2).unwrap().action.is_none());
    sim.combat.insert_actor(Combatant::new_hero(
        3,
        "Second",
        Some(Point::new(1000, 0, 0)),
    ));
    for tick in 1..=800 {
        sim.tick = tick;
        drain(&mut sim, &mut engine, tick);
    }
    assert_eq!(sim.combat.actor(2).unwrap().target, Some(3));
    assert!(sim.combat.actor(3).unwrap().hp < 500);
}

#[test]
fn boss_retries_a_missing_route_but_resets_if_it_stays_unreachable() {
    let mut sim = sim();
    let home = home_point(&sim);
    let goal = point_between(&mut sim, home, 7.0, 10.0);
    let missing = Point::new(goal.x, goal.y, goal.height + 3000);
    let mut hero = Combatant::new_hero(1, "Hero", Some(missing));
    hero.region = Some("town".to_string());
    sim.combat.insert_actor(hero);
    spawn_monster(&mut sim, 50, "vesperion", home);
    let boss = sim.combat.actor_mut(50).unwrap();
    boss.home = Some(home);
    boss.region = Some("town".to_string());
    boss.leash = 22.0;
    boss.hp -= 100;

    let decide = |sim: &mut Sim, tick| {
        sim.tick = tick;
        run(
            sim,
            Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
        );
    };
    decide(&mut sim, 0);
    let boss = sim.combat.actor(50).unwrap();
    assert_eq!(boss.target, Some(1));
    assert!(!boss.recovering());
    sim.combat.actor_mut(1).unwrap().point = Some(goal);
    decide(&mut sim, 30);
    let boss = sim.combat.actor_mut(50).unwrap();
    assert!(boss.movement.as_ref().unwrap().is_moving());
    boss.movement.as_mut().unwrap().stop_moving(31);
    sim.combat.actor_mut(1).unwrap().point = Some(missing);
    for tick in (60..=240).step_by(30) {
        decide(&mut sim, tick);
        assert_eq!(sim.combat.actor(50).unwrap().target, Some(1));
    }
    decide(&mut sim, 270);
    let boss = sim.combat.actor(50).unwrap();
    assert_eq!(boss.target, None);
    assert!(boss.recovering());
}

#[test]
fn monster_gives_up_when_the_target_leaves_twice_its_leash() {
    let mut sim = sim();
    let home = home_point(&sim);
    let near = point_between(&mut sim, home, 4.0, 8.0);
    let far = point_between(&mut sim, home, 25.0, 40.0);
    let mut hero = Combatant::new_hero(1, "Hero", Some(far));
    hero.region = Some("town".to_string());
    sim.combat.insert_actor(hero);
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(50, &definition, Some(near));
    monster.home = Some(home);
    monster.region = Some("town".to_string());
    monster.leash = 10.0;
    monster.aggro_radius = 100.0;
    monster.target = Some(1);
    monster.movement = MovementState::new(near, 2).ok();
    sim.combat.insert_actor(monster);
    sim.tick = 1;

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    let monster = sim.combat.actor(50).unwrap();
    assert_eq!(monster.target, None);
    assert!(monster.returning());
    assert!(monster.recovering());
    let movement = monster.movement.as_ref().unwrap();
    assert!(movement.is_moving());
    assert_eq!(movement.goal().unwrap().horizontal(), home.horizontal());
}

#[test]
fn monster_switches_targets_when_its_target_leaves_its_leash() {
    let mut sim = sim();
    let home = home_point(&sim);
    let near = point_between(&mut sim, home, 4.0, 8.0);
    let far = point_between(&mut sim, home, 25.0, 40.0);
    for (id, point) in [(1, far), (3, home)] {
        let mut hero = Combatant::new_hero(id, format!("Hero {id}"), Some(point));
        hero.region = Some("town".to_string());
        sim.combat.insert_actor(hero);
    }
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(50, &definition, Some(near));
    monster.home = Some(home);
    monster.region = Some("town".to_string());
    monster.leash = 10.0;
    monster.aggro_radius = 100.0;
    monster.target = Some(1);
    monster.movement = MovementState::new(near, 2).ok();
    sim.combat.insert_actor(monster);
    sim.tick = 1;

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    let monster = sim.combat.actor(50).unwrap();
    assert_eq!(monster.target, Some(3));
    assert!(!monster.returning());
    assert!(!monster.recovering());
}

#[test]
fn monster_switches_targets_when_its_target_leaves_the_region() {
    let mut sim = sim();
    let home = home_point(&sim);
    let near = point_between(&mut sim, home, 4.0, 8.0);
    let mut departed = Combatant::new_hero(1, "Departed", Some(near));
    departed.region = Some("wetlands".to_string());
    sim.combat.insert_actor(departed);
    let mut ally = Combatant::new_hero(3, "Ally", Some(home));
    ally.region = Some("town".to_string());
    sim.combat.insert_actor(ally);
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(50, &definition, Some(near));
    monster.home = Some(home);
    monster.region = Some("town".to_string());
    monster.leash = 10.0;
    monster.aggro_radius = 100.0;
    monster.target = Some(1);
    monster.movement = MovementState::new(near, 2).ok();
    sim.combat.insert_actor(monster);
    sim.tick = 1;

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    let monster = sim.combat.actor(50).unwrap();
    assert_eq!(monster.target, Some(3));
    assert!(!monster.returning());
    assert!(!monster.recovering());
}

#[test]
fn monster_switches_targets_after_its_target_dies() {
    let mut sim = sim();
    let home = home_point(&sim);
    let near = point_between(&mut sim, home, 4.0, 8.0);
    let mut fallen = Combatant::new_hero(1, "Fallen", Some(near));
    fallen.region = Some("town".to_string());
    fallen.hp = 0;
    fallen.dead = true;
    sim.combat.insert_actor(fallen);
    let mut ally = Combatant::new_hero(3, "Ally", Some(home));
    ally.region = Some("town".to_string());
    sim.combat.insert_actor(ally);
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(50, &definition, Some(near));
    monster.home = Some(home);
    monster.region = Some("town".to_string());
    monster.leash = 10.0;
    monster.aggro_radius = 100.0;
    monster.target = Some(1);
    monster.movement = MovementState::new(near, 2).ok();
    sim.combat.insert_actor(monster);
    sim.tick = 1;

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    let monster = sim.combat.actor(50).unwrap();
    assert_eq!(monster.target, Some(3));
    assert!(!monster.returning());
}

#[test]
fn monster_cleanses_and_heals_after_losing_its_last_target() {
    let mut sim = sim();
    let home = home_point(&sim);
    let near = point_between(&mut sim, home, 4.0, 8.0);
    let far = point_between(&mut sim, home, 25.0, 40.0);
    add_active_hero(&mut sim, 1, "town");
    let mut hero = Combatant::new_hero(1, "Hero", Some(far));
    hero.region = Some("town".to_string());
    sim.combat.insert_actor(hero);
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(50, &definition, Some(near));
    monster.home = Some(home);
    monster.region = Some("town".to_string());
    monster.leash = 10.0;
    monster.aggro_radius = 100.0;
    monster.target = Some(1);
    monster.hp = 10;
    monster.movement = MovementState::new(near, 2).ok();
    sim.combat.insert_actor(monster);
    sim.tick = 1;
    let _ = apply_effect(&mut sim, 1, 50, "chilled", 1, 1);
    assert!(
        sim.combat
            .actor(50)
            .unwrap()
            .effects
            .find_by_key("chilled")
            .is_some()
    );

    sim.world.despawn(1);
    let _ = sim.world.spawn(1, "wetlands");
    sim.combat.remove_actor(1);

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    let monster = sim.combat.actor(50).unwrap();
    assert_eq!(monster.target, None);
    assert!(monster.returning());
    assert!(monster.recovering());
    assert_eq!(monster.hp, 10);
    assert!(
        monster
            .effects
            .entries()
            .iter()
            .all(|effect| effect.carrier)
    );

    for (tick, expected) in [(5, 16), (105, 22), (205, 28), (305, 32)] {
        sim.tick = tick;
        let _ = run(
            &mut sim,
            Event::Combat(CombatEvent::MonsterRegenDue { actor: 50 }),
        );
        assert_eq!(sim.combat.actor(50).unwrap().hp, expected);
    }
    assert!(!sim.combat.actor(50).unwrap().recovering());
}

#[test]
fn monster_keeps_a_target_inside_twice_its_leash() {
    let mut sim = sim();
    let home = home_point(&sim);
    let near = point_between(&mut sim, home, 4.0, 8.0);
    let target = point_between(&mut sim, home, 12.0, 18.0);
    let mut hero = Combatant::new_hero(1, "Hero", Some(target));
    hero.region = Some("town".to_string());
    sim.combat.insert_actor(hero);
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(50, &definition, Some(near));
    monster.home = Some(home);
    monster.region = Some("town".to_string());
    monster.leash = 10.0;
    monster.aggro_radius = 100.0;
    monster.target = Some(1);
    monster.movement = MovementState::new(near, 2).ok();
    sim.combat.insert_actor(monster);
    sim.tick = 1;

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    let monster = sim.combat.actor(50).unwrap();
    assert_eq!(monster.target, Some(1));
    assert!(!monster.returning());
}

#[test]
fn monster_does_not_aggro_between_one_and_twice_its_leash() {
    let mut sim = sim();
    let home = home_point(&sim);
    let target = point_between(&mut sim, home, 12.0, 18.0);
    let mut hero = Combatant::new_hero(1, "Hero", Some(target));
    hero.region = Some("town".to_string());
    sim.combat.insert_actor(hero);
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(50, &definition, Some(home));
    monster.home = Some(home);
    monster.region = Some("town".to_string());
    monster.leash = 10.0;
    monster.aggro_radius = 100.0;
    monster.movement = MovementState::new(home, 2).ok();
    sim.combat.insert_actor(monster);
    sim.tick = 1;

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    assert_eq!(sim.combat.actor(50).unwrap().target, None);
}

#[test]
fn monster_does_not_aggro_a_hero_past_its_leash() {
    let mut sim = sim();
    let home = home_point(&sim);
    let far = point_between(&mut sim, home, 25.0, 40.0);
    let mut hero = Combatant::new_hero(1, "Hero", Some(far));
    hero.region = Some("town".to_string());
    sim.combat.insert_actor(hero);
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(50, &definition, Some(home));
    monster.home = Some(home);
    monster.region = Some("town".to_string());
    monster.leash = 10.0;
    monster.aggro_radius = 100.0;
    monster.movement = MovementState::new(home, 2).ok();
    sim.combat.insert_actor(monster);
    sim.tick = 1;

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    let monster = sim.combat.actor(50).unwrap();
    assert_eq!(monster.target, None);
    assert!(!monster.movement.as_ref().unwrap().is_moving());
}

#[test]
fn monster_wanders_inside_its_home_radius() {
    let mut sim = sim();
    let home = home_point(&sim);
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(50, &definition, Some(home));
    monster.home = Some(home);
    monster.region = Some("town".to_string());
    monster.leash = 20.0;
    monster.wander = 8.0;
    monster.aggro_radius = 0.0;
    monster.movement = MovementState::new(home, 2).ok();
    sim.combat.insert_actor(monster);

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    assert!(
        !sim.combat
            .actor(50)
            .unwrap()
            .movement
            .as_ref()
            .unwrap()
            .is_moving()
    );

    sim.tick = 100;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterDecideDue { actor: 50 }),
    );
    let monster = sim.combat.actor(50).unwrap();
    let movement = monster.movement.as_ref().unwrap();
    assert!(movement.is_moving());
    let goal = movement.goal().unwrap();
    let radius = crate::game::combat::core::geometry::distance(home, goal);
    assert!(radius <= 8.0, "wander goal {radius} m from home");
    assert!(radius > 1.0);
}

#[test]
fn monster_movement_events_advance_in_five_tick_batches_while_idle() {
    let mut sim = sim();
    let home = home_point(&sim);
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(50, &definition, Some(home));
    monster.home = Some(home);
    monster.region = Some("town".to_string());
    monster.leash = 20.0;
    monster.wander = 8.0;
    monster.aggro_radius = 0.0;
    monster.movement = MovementState::new(home, 2).ok();
    sim.combat.insert_actor(monster);

    let _ = super::monster_decide_due::handle(&mut sim, 50).unwrap();
    sim.tick = 100;
    let start = super::monster_decide_due::handle(&mut sim, 50).unwrap();
    let first_move = start
        .iter()
        .find_map(|event| match event {
            Event::Scheduled { at, event, .. } => match event.as_ref() {
                Event::Combat(CombatEvent::MonsterMoveDue { actor }) if *actor == 50 => Some(*at),
                _ => None,
            },
            _ => None,
        })
        .expect("first movement event");
    assert_eq!(first_move, 101);

    sim.tick = first_move;
    let before = sim.combat.actor(50).unwrap().point;
    let first = super::monster_move_due::handle(&mut sim, 50).unwrap();
    assert_ne!(sim.combat.actor(50).unwrap().point, before);
    let next = first
        .iter()
        .find_map(|event| match event {
            Event::Scheduled { at, event, .. } => match event.as_ref() {
                Event::Combat(CombatEvent::MonsterMoveDue { actor }) if *actor == 50 => Some(*at),
                _ => None,
            },
            _ => None,
        })
        .expect("next movement event");
    assert_eq!(next, first_move + 5);

    sim.combat.actor_mut(50).unwrap().target = Some(1);
    sim.tick = next;
    let second = super::monster_move_due::handle(&mut sim, 50).unwrap();
    let next = second
        .iter()
        .find_map(|event| match event {
            Event::Scheduled { at, event, .. } => match event.as_ref() {
                Event::Combat(CombatEvent::MonsterMoveDue { actor }) if *actor == 50 => Some(*at),
                _ => None,
            },
            _ => None,
        })
        .expect("following movement event");
    assert_eq!(next, first_move + 6, "combat movement runs every tick");
}

#[test]
fn a_chest_opens_on_arrival_and_ignores_damage() {
    let mut sim = sim();
    let mut hero = Combatant::new_hero(1, "Scout", Some(Point::new(5000, 0, 0)));
    hero.abilities
        .insert(0, "auto_attack_longsword_t1".to_string());
    sim.combat.insert_actor(hero);
    spawn_monster(&mut sim, 2, "chest_t3", Point::new(0, 0, 0));
    run(&mut sim, direct_damage(1, 2, 900));
    assert_eq!(sim.combat.actor(2).unwrap().hp, 1);

    let opens = |sim: &mut Sim, distance: i32| {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.point = Some(Point::new(distance, 0, 0));
        hero.target = Some(2);
        let generation = hero.target_generation;
        super::auto_attack_due::handle(sim, 1, 2, generation)
            .unwrap()
            .iter()
            .any(|event| matches!(event, Event::Chest(ChestEvent::Open { hero: 1, chest: 2 })))
    };
    assert!(!opens(&mut sim, 5000), "too far away");
    assert!(opens(&mut sim, 1500));
    assert!(sim.combat.actor(1).unwrap().action.is_none(), "no swing");
}

#[test]
fn dead_monster_is_removed_from_the_world() {
    let mut sim = duel();
    run(
        &mut sim,
        Event::Combat(CombatEvent::Defeated {
            actor: 2,
            killer: Some(1),
            from_effect: false,
        }),
    );
    assert!(sim.combat.actor(2).is_some_and(|monster| monster.dead));
    run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterRemove { actor: 2 }),
    );
    assert!(sim.combat.actor(2).is_none());
}

#[test]
fn removing_a_target_keeps_an_executing_cast_until_resolution() {
    let mut sim = duel();
    start(&mut sim, "bonk_t1", 1, 1, 100);
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterRemove { actor: 2 }),
    );
    assert!(sim.combat.actor(2).is_none());
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.target, Some(2));
    assert!(hero.action.is_some());

    sim.tick = 100;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::ActionResolved {
            actor: 1,
            action_id: 1,
        }),
    );
    assert!(sim.combat.actor(1).unwrap().action.is_none());
}

#[test]
fn removing_a_hero_leaves_other_targets_for_their_next_turn() {
    let mut sim = duel_pair();
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.target = Some(2);
        hero.inspected = Some(2);
    }
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::HeroRemoved { actor: 2 }),
    );
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.target, Some(2));
    assert_eq!(hero.inspected, Some(2));

    sim.tick = 5;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }),
    );
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.target, None);
    assert_eq!(hero.inspected, None);
}

#[test]
fn monster_skills_start_while_silenced() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "cindermaw", Point::new(1000, 0, 0));
    apply_effect(&mut sim, 2, 2, "silenced", 1, 1);
    actions::start(&mut sim, 2, ActionSource::Monster, 1, "bonk_t5", Some(1)).unwrap();
}

#[test]
fn monster_weapon_skill_consumes_exposed() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "cindermaw", Point::new(1000, 0, 0));
    apply_effect(&mut sim, 2, 2, "exposed", 1, 1);
    assert!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("exposed")
            .is_some()
    );
    let (action, mut engine) = start_monster_action(&mut sim, 2, 1, "bonk_t5");
    sim.tick = action.resolve_tick;
    engine.drain(sim.tick, &mut |event| dispatch(&mut sim, event));
    assert!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("exposed")
            .is_none()
    );
}

#[test]
fn frame_sources_are_signed_and_per_source_effects_are_merged() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    sim.combat.actor_mut(1).unwrap().region = Some("town".to_string());
    for id in [2, 3] {
        let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
        let mut monster = Combatant::from_monster(id, &definition, Some(Point::new(1000, 0, 0)));
        monster.region = Some("town".to_string());
        sim.combat.insert_actor(monster);
    }
    let silenced = sim.catalogs.combat.effect("silenced").unwrap().clone();
    let apply = EffectApply::from_definition(&silenced, 2, 1, 1, 1).with_duration_ticks(0);
    effects::apply(&mut sim.combat, &sim.catalogs.combat, sim.tick, apply).unwrap();
    let bleed = sim.catalogs.combat.effect("bleed").unwrap().clone();
    for source in [2, 3] {
        let apply = EffectApply::from_definition(&bleed, source, 1, 1, 1).with_duration_ticks(0);
        effects::apply(&mut sim.combat, &sim.catalogs.combat, sim.tick, apply).unwrap();
    }
    let frame = crate::game::combat::frame::build(&mut sim, "town", 1, Arc::new(Vec::new()));
    let status = frame.heroes.get(&1).unwrap();
    assert_eq!(status.effects.get("silenced").unwrap().source, -2);
    let merged = status.effects.get("bleed").unwrap();
    assert_eq!(merged.count, 2);
    assert_eq!(merged.source, 0);
    assert_eq!(merged.next, 0);
    assert_eq!(merged.absorbed, 0);
}

#[test]
fn frame_shows_disrupt_marks_by_viewer_rules() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    sim.combat.actor_mut(1).unwrap().region = Some("town".to_string());
    for id in [2, 3] {
        let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
        let mut monster = Combatant::from_monster(id, &definition, Some(Point::new(1000, 0, 0)));
        monster.region = Some("town".to_string());
        sim.combat.insert_actor(monster);
    }
    let disrupt = sim.catalogs.combat.effect("disrupt").unwrap().clone();
    let apply = EffectApply::from_definition(&disrupt, 2, 1, 1, 1).with_duration_ticks(0);
    effects::apply(&mut sim.combat, &sim.catalogs.combat, sim.tick, apply).unwrap();
    let frame = crate::game::combat::frame::build(&mut sim, "town", 1, Arc::new(Vec::new()));
    let mark = frame
        .heroes
        .get(&1)
        .unwrap()
        .effects
        .get("disrupt")
        .unwrap();
    assert_eq!(mark.source, -2);
    assert_eq!(mark.count, 1);
    assert_eq!(mark.next, 0);
    let apply = EffectApply::from_definition(&disrupt, 3, 1, 1, 1).with_duration_ticks(0);
    effects::apply(&mut sim.combat, &sim.catalogs.combat, sim.tick, apply).unwrap();
    let frame = crate::game::combat::frame::build(&mut sim, "town", 1, Arc::new(Vec::new()));
    let mark = frame
        .heroes
        .get(&1)
        .unwrap()
        .effects
        .get("disrupt")
        .unwrap();
    assert_eq!(mark.source, 0);
    assert_eq!(mark.count, 2);
}

#[test]
fn arena_opponents_are_hostile_and_other_matches_are_not() {
    let mut sim = sim();
    for (id, arena, party) in [
        (1, 5, None),
        (2, 5, None),
        (3, 6, None),
        (4, 5, Some(7)),
        (5, 5, Some(7)),
    ] {
        let mut hero = Combatant::new_hero(id, "Hero", Some(Point::new(0, 0, 0)));
        hero.region = Some("arena".to_string());
        hero.arena_match = Some(arena);
        hero.party = party;
        sim.combat.insert_actor(hero);
    }
    assert!(sim.combat.hostile(1, 2));
    assert!(sim.combat.hostile(1, 4));
    assert!(!sim.combat.hostile(1, 3));
    assert!(!sim.combat.hostile(4, 5));
}

/// Sharing one roster must not change a single byte for any viewer.
#[test]
fn shared_roster_sends_every_viewer_the_same_bytes() {
    use crate::game::combat::frame;
    use crate::protocol::messages::combat_update::{combat_signature, encode_combat_frames_with};
    let mut sim = sim();
    for id in 1..=12 {
        let mut hero = Combatant::new_hero(id, format!("Hero {id}"), Some(Point::new(0, 0, 0)));
        hero.region = Some("town".to_string());
        hero.safe = id % 3 == 0;
        hero.party = (id > 8).then_some(7);
        hero.spectating = id == 11;
        sim.combat.insert_actor(hero);
    }
    for (one, other) in [(1, 2), (3, 6)] {
        for (id, rival) in [(one, other), (other, one)] {
            let hero = sim.combat.actor_mut(id).unwrap();
            hero.opponent = Some(rival);
            hero.duel_start = Some(Point::new(0, 0, 0));
        }
    }
    sim.combat.actor_mut(4).unwrap().hp = 0;
    for id in [100, 101, 102, 103] {
        let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
        let mut monster = Combatant::from_monster(id, &definition, Some(Point::new(1000, 0, 0)));
        monster.region = Some("town".to_string());
        sim.combat.insert_actor(monster);
    }
    sim.combat.actor_mut(103).unwrap().hp -= 1;
    for (effect, source, target) in [
        ("disrupt", 1, 5),
        ("disrupt", 2, 5),
        ("disrupt", 5, 101),
        ("disrupt", 6, 1),
        ("bleed", 100, 5),
        ("bleed", 100, 7),
        ("bleed", 101, 12),
        ("silenced", 3, 102),
    ] {
        let definition = sim.catalogs.combat.effect(effect).unwrap().clone();
        let apply =
            EffectApply::from_definition(&definition, source, target, 1, 1).with_duration_ticks(0);
        effects::apply(&mut sim.combat, &sim.catalogs.combat, sim.tick, apply).unwrap();
    }
    let actors: Vec<i64> = sim.combat.actors.keys().copied().collect();
    let roster = |sim: &Sim| Arc::new(frame::roster(sim, "town", &actors).unwrap());
    let town = roster(&sim);
    assert_eq!(town.personal, [1, 5, 101]);
    let none = Arc::new(Vec::new());
    let mut signatures = Vec::new();
    // 99 is not on the map.
    for viewer in (1..=12).chain([99]) {
        let whole = frame::build(&mut sim, "town", viewer, none.clone());
        let resources = whole.resources.clone();
        let shared = frame::build_shared(
            &mut sim,
            "town",
            viewer,
            none.clone(),
            resources,
            town.clone(),
        );
        for resources in [true, false] {
            let bytes = |frame| {
                encode_combat_frames_with(frame, 7, resources)
                    .unwrap()
                    .into_iter()
                    .map(|message| message.bytes)
                    .collect::<Vec<_>>()
            };
            assert_eq!(bytes(&whole), bytes(&shared), "viewer {viewer}");
        }
        signatures.push((viewer, combat_signature(&shared).unwrap()));
    }
    let signature = |sim: &mut Sim, viewer| {
        let town = roster(sim);
        let frame = frame::build_shared(
            sim,
            "town",
            viewer,
            none.clone(),
            Arc::new(Vec::new()),
            town,
        );
        combat_signature(&frame).unwrap()
    };
    // Nothing changed, so nobody needs a new frame.
    sim.tick += 10;
    for (viewer, before) in &signatures {
        assert_eq!(signature(&mut sim, *viewer), *before, "viewer {viewer}");
    }
    // Health is news for everyone; a safe zone changes who is hostile.
    sim.combat.actor_mut(7).unwrap().hp -= 1;
    assert_ne!(signature(&mut sim, 1), signatures[0].1);
    sim.combat.actor_mut(7).unwrap().hp += 1;
    sim.combat.actor_mut(8).unwrap().safe = true;
    assert_ne!(signature(&mut sim, 1), signatures[0].1);
}

#[test]
fn frame_omits_untouched_monsters_without_a_basic_attack() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    sim.combat.actor_mut(1).unwrap().region = Some("town".to_string());
    let definition = sim.catalogs.combat.monster("bee").unwrap().clone();
    let mut monster = Combatant::from_monster(2, &definition, Some(Point::new(1000, 0, 0)));
    monster.region = Some("town".to_string());
    sim.combat.insert_actor(monster);
    let frame = crate::game::combat::frame::build(&mut sim, "town", 1, Arc::new(Vec::new()));
    assert!(frame.monsters.is_empty());
    let original = sim.combat.actor(2).unwrap().original_max_hp;
    sim.combat.actor_mut(2).unwrap().hp = original - 1;
    sim.combat.actor_mut(2).unwrap().target = Some(1);
    let frame = crate::game::combat::frame::build(&mut sim, "town", 1, Arc::new(Vec::new()));
    assert_eq!(frame.monsters.get(&2).unwrap().target, 1);
}

#[test]
fn instant_skill_keeps_the_running_windup() {
    let mut sim = duel();
    sim.combat.actor_mut(2).unwrap().point = Some(Point::new(100, 0, 0));
    let hero = sim.combat.actor_mut(1).unwrap();
    hero.abilities.insert(1, "impale_t1".to_string());
    hero.abilities.insert(2, "tower_wall_t1".to_string());
    actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 1 },
        1,
        "impale_t1",
        Some(2),
    )
    .unwrap();
    let windup_id = sim.combat.actor(1).unwrap().action.as_ref().unwrap().id;
    let commit_tick = sim
        .combat
        .actor(1)
        .unwrap()
        .action
        .as_ref()
        .unwrap()
        .commit_tick;
    sim.tick = 5;
    actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 2 },
        2,
        "tower_wall_t1",
        None,
    )
    .unwrap();
    let actor = sim.combat.actor(1).unwrap();
    let instant_id = actor.action.as_ref().unwrap().id;
    assert_eq!(actor.action.as_ref().unwrap().ability_key, "tower_wall_t1");
    assert_eq!(
        actor.suspended_action.as_ref().unwrap().ability_key,
        "impale_t1"
    );
    assert_ne!(instant_id, windup_id);
    run(
        &mut sim,
        Event::Combat(CombatEvent::ActionUnlocked {
            actor: 1,
            action_id: instant_id,
        }),
    );
    let actor = sim.combat.actor(1).unwrap();
    assert_eq!(actor.action.as_ref().unwrap().ability_key, "impale_t1");
    assert_eq!(actor.action.as_ref().unwrap().commit_tick, commit_tick);
    assert!(actor.suspended_action.is_none());
}

#[test]
fn duel_invitation_accept_starts_the_duel_for_both_players() {
    let mut sim = duel_pair();
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelRequested {
            conn: ConnId(1),
            sequence: 1,
            target: 2,
        }),
    );
    assert_eq!(sim.combat.actor(1).unwrap().opponent, Some(2));
    assert_eq!(sim.combat.actor(2).unwrap().opponent, Some(1));
    assert!(sim.combat.actor(2).unwrap().invited);
    assert_eq!(sim.combat.actor(1).unwrap().message, "Duel invitation sent");

    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelResponded {
            conn: ConnId(2),
            sequence: 2,
            target: 1,
            accept: true,
        }),
    );
    for (actor, opponent) in [(1, 2), (2, 1)] {
        let actor_ref = sim.combat.actor(actor).unwrap();
        assert!(actor_ref.duel_start.is_some());
        assert_eq!(actor_ref.target, Some(opponent));
        assert_eq!(actor_ref.duel_ready, 300);
        assert_eq!(actor_ref.message, "");
        assert!(!actor_ref.invited);
    }
}

#[test]
fn duel_countdown_blocks_actions_basic_attacks_and_the_frame_reports_it() {
    let mut sim = duel_pair();
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelRequested {
            conn: ConnId(1),
            sequence: 1,
            target: 2,
        }),
    );
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelResponded {
            conn: ConnId(2),
            sequence: 2,
            target: 1,
            accept: true,
        }),
    );
    let frame = crate::game::combat::frame::build(&mut sim, "town", 1, Arc::new(Vec::new()));
    assert_eq!(frame.duel_ready, 300);
    let started = actions::start(
        &mut sim,
        1,
        ActionSource::AutoAttack,
        0,
        "melee_auto_attack",
        Some(2),
    );
    assert!(matches!(started, Err(message) if message.is_empty()));
    sim.tick = 5;
    sim.combat.actor_mut(1).unwrap().target = Some(2);
    sim.combat
        .actor_mut(1)
        .unwrap()
        .abilities
        .insert(0, "melee_auto_attack".to_string());
    run(
        &mut sim,
        Event::Combat(CombatEvent::AutoAttackDue {
            actor: 1,
            target: 2,
            generation: 0,
        }),
    );
    assert!(sim.combat.actor(1).unwrap().action.is_none());
}

#[test]
fn duel_defeat_heals_both_players_and_clears_the_duel() {
    let mut sim = duel_pair();
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelRequested {
            conn: ConnId(1),
            sequence: 1,
            target: 2,
        }),
    );
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelResponded {
            conn: ConnId(2),
            sequence: 2,
            target: 1,
            accept: true,
        }),
    );
    sim.combat.actor_mut(2).unwrap().hp = 1;
    // The three second countdown still blocks duel damage.
    run(&mut sim, direct_damage(1, 2, 10_000));
    assert_eq!(sim.combat.actor(2).unwrap().hp, 1);
    sim.tick = 300;
    run(&mut sim, direct_damage(1, 2, 10_000));
    let loser = sim.combat.actor(2).unwrap();
    assert_eq!(loser.hp, loser.max_hp());
    assert!(!loser.dead);
    assert_eq!(loser.opponent, None);
    assert_eq!(loser.message, "Duel lost");
    let winner = sim.combat.actor(1).unwrap();
    assert_eq!(winner.opponent, None);
    assert_eq!(winner.message, "Duel won");
}

#[test]
fn duel_invitation_expires_on_a_hero_turn() {
    let mut sim = duel_pair();
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelRequested {
            conn: ConnId(1),
            sequence: 1,
            target: 2,
        }),
    );
    sim.tick = 2000;
    run(
        &mut sim,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: 2 }),
    );
    for actor in [1, 2] {
        let actor_ref = sim.combat.actor(actor).unwrap();
        assert_eq!(actor_ref.opponent, None);
        assert!(!actor_ref.invited);
        assert_eq!(actor_ref.message, "Duel invitation expired");
    }
}

#[test]
fn duel_ends_when_an_active_player_walks_away() {
    let mut sim = duel_pair();
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelRequested {
            conn: ConnId(1),
            sequence: 1,
            target: 2,
        }),
    );
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelResponded {
            conn: ConnId(2),
            sequence: 2,
            target: 1,
            accept: true,
        }),
    );
    sim.combat.actor_mut(1).unwrap().point = Some(Point::new(100_000, 0, 0));
    run(
        &mut sim,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }),
    );
    assert_eq!(sim.combat.actor(1).unwrap().duel_leave, 300);
    assert!(sim.combat.actor(1).unwrap().duel_start.is_some());
    sim.tick = 300;
    run(
        &mut sim,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }),
    );
    for actor in [1, 2] {
        let actor_ref = sim.combat.actor(actor).unwrap();
        assert_eq!(actor_ref.opponent, None);
        assert!(actor_ref.duel_start.is_none());
        assert_eq!(actor_ref.duel_leave, 0);
    }
    let messages = [1, 2].map(|id| sim.combat.actor(id).unwrap().message.clone());
    assert_eq!(messages[0], "Duel lost: you left the duel area");
    assert_eq!(messages[1], "Duel won: your opponent left the duel area");
}

#[test]
fn active_duel_ends_before_a_due_effect_ticks() {
    let mut sim = duel_pair();
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelRequested {
            conn: ConnId(1),
            sequence: 1,
            target: 2,
        }),
    );
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelResponded {
            conn: ConnId(2),
            sequence: 2,
            target: 1,
            accept: true,
        }),
    );
    sim.combat.actor_mut(1).unwrap().duel_ready = 0;
    let burn = apply_effect(&mut sim, 2, 1, "burn", 1, 1);
    sim.combat.actor_mut(1).unwrap().point = Some(Point::new(100_000, 0, 0));

    // The time to come back is over.
    sim.combat.actor_mut(1).unwrap().duel_leave = 1;
    sim.tick = 100;
    tick(&mut sim, 1, burn, 100);

    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.hp, 500);
    assert!(hero.effects.entries().is_empty());
    assert_eq!(hero.opponent, None);
    assert_eq!(sim.combat.actor(2).unwrap().opponent, None);
}

#[test]
fn cancel_clears_active_and_suspended_actions() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    let end_tick = sim.tick + 100;
    start(&mut sim, "bonk_t1", 1, 1, end_tick);
    let suspended = sim.combat.actor(1).unwrap().action.clone().unwrap();
    sim.combat.actor_mut(1).unwrap().suspended_action = Some(Box::new(suspended));
    run(
        &mut sim,
        Event::Combat(CombatEvent::CancelRequested { actor: 1 }),
    );
    let actor = sim.combat.actor(1).unwrap();
    assert!(actor.action.is_none());
    assert!(actor.suspended_action.is_none());
    assert!(actor.target.is_none());
}

#[test]
fn duel_outcome_dispatches_through_the_event_loop() {
    let mut sim = duel_pair();
    let actor = sim.combat.actor_mut(1).unwrap();
    actor.opponent = Some(2);
    actor.invited = true;
    actor.expires = 0;
    let other = sim.combat.actor_mut(2).unwrap();
    other.opponent = Some(1);
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelEndRequested {
            actor: 1,
            outcome: DuelOutcome::Declined,
        }),
    );
    assert_eq!(sim.combat.actor(1).unwrap().message, "Duel ended");
    assert_eq!(
        sim.combat.actor(2).unwrap().message,
        "Duel invitation declined"
    );
}

#[test]
fn duel_end_clears_combat_effects_but_keeps_passive_carriers() {
    let mut sim = duel_pair();
    {
        let actor = sim.combat.actor_mut(1).unwrap();
        actor.opponent = Some(2);
        actor.duel_start = Some(Point::new(0, 0, 0));
    }
    {
        let actor = sim.combat.actor_mut(2).unwrap();
        actor.opponent = Some(1);
        actor.duel_start = Some(Point::new(1000, 0, 0));
    }
    apply_effect(&mut sim, 1, 1, "sunward_amulet_t1", 1, 1);
    apply_effect(&mut sim, 1, 1, "stealth", 1, 1);
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelEndRequested {
            actor: 1,
            outcome: DuelOutcome::Ended,
        }),
    );
    let actor = sim.combat.actor(1).unwrap();
    assert!(actor.effects.find_by_key("sunward_amulet_t1").is_some());
    assert!(actor.effects.find_by_key("stealth").is_none());
}

#[test]
fn duel_end_runs_bulwark_expire_for_absorbed_damage() {
    let mut sim = duel_pair();
    {
        let actor = sim.combat.actor_mut(1).unwrap();
        actor.opponent = Some(2);
        actor.duel_start = Some(Point::new(0, 0, 0));
        actor.hp = 100;
    }
    {
        let actor = sim.combat.actor_mut(2).unwrap();
        actor.opponent = Some(1);
        actor.duel_start = Some(Point::new(1000, 0, 0));
    }
    let definition = sim
        .catalogs
        .combat
        .effect("bulwark_shield")
        .unwrap()
        .clone();
    let apply = EffectApply::from_definition(&definition, 1, 1, 1, 20)
        .with_value("bulwark_initial_stacks", 20);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    hit(&mut sim, 2, 1, 10);
    assert_eq!(sim.combat.actor(1).unwrap().hp, 100);
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelEndRequested {
            actor: 1,
            outcome: DuelOutcome::Ended,
        }),
    );
    assert_eq!(sim.combat.actor(1).unwrap().hp, 103);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("bulwark_shield")
            .is_none()
    );
}

#[test]
fn leaving_battle_ends_duel_cancels_and_clears_effects() {
    let mut sim = duel_pair();
    {
        let actor = sim.combat.actor_mut(1).unwrap();
        actor.opponent = Some(2);
        actor.duel_start = Some(Point::new(0, 0, 0));
        actor.target = Some(2);
        actor.engaged_until = 5000;
    }
    {
        let actor = sim.combat.actor_mut(2).unwrap();
        actor.opponent = Some(1);
        actor.duel_start = Some(Point::new(1000, 0, 0));
    }
    let end_tick = sim.tick + 100;
    start(&mut sim, "bonk_t1", 1, 1, end_tick);
    apply_effect(&mut sim, 1, 1, "sunward_amulet_t1", 1, 1);
    apply_effect(&mut sim, 1, 1, "stealth", 1, 1);
    run(
        &mut sim,
        Event::Combat(CombatEvent::LeaveBattleRequested { actor: 1 }),
    );
    let actor = sim.combat.actor(1).unwrap();
    assert!(sim.combat.actor(1).is_some());
    assert!(actor.action.is_none());
    assert!(actor.target.is_none());
    assert_eq!(actor.opponent, None);
    assert_eq!(actor.message, "Duel lost: you left the duel area");
    assert!(actor.effects.find_by_key("sunward_amulet_t1").is_some());
    assert!(actor.effects.find_by_key("stealth").is_none());
    assert!(sim.combat.actor(2).unwrap().duel_start.is_none());
}
#[test]
fn resolve_presentation_follows_the_accessory_trigger() {
    let mut sim = duel();
    sim.combat.actor_mut(1).unwrap().region = Some("town".to_string());
    let definition = sim
        .catalogs
        .combat
        .effect("sunward_amulet_t1")
        .unwrap()
        .clone();
    let apply = EffectApply::from_definition(&definition, 1, 1, 1, 1).with_duration_ticks(0);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    sim.combat.actor_mut(1).unwrap().hp = 100;
    sim.frame_events.clear();
    start(&mut sim, "kite_guarded_advance_t1", 1, 1, 0);
    let actor = sim.combat.actor_mut(1).unwrap();
    actor.target = None;
    actor.action.as_mut().unwrap().target = None;
    resolve(&mut sim);
    let events = sim.frame_events.get("town").unwrap();
    let kinds: Vec<&str> = events.iter().map(|event| event.kind.as_str()).collect();
    let accessory = kinds.iter().position(|kind| *kind == "accessory");
    let resolve = kinds.iter().position(|kind| *kind == "resolve");
    assert!(accessory.is_some());
    assert!(resolve.is_some());
    assert!(accessory.unwrap() < resolve.unwrap());
    assert_eq!(sim.combat.actor(1).unwrap().hp, 100 + 10 * 15 / 100);
}

#[test]
fn blocked_charge_keeps_the_accessory_passive_trigger() {
    let mut sim = duel();
    let definition = sim
        .catalogs
        .combat
        .effect("sunward_amulet_t1")
        .unwrap()
        .clone();
    let apply = EffectApply::from_definition(&definition, 1, 1, 1, 1).with_duration_ticks(0);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    sim.combat.actor_mut(1).unwrap().hp = 100;
    sim.combat.actor_mut(2).unwrap().point = Some(Point::new(10_000, 0, 0));
    start(&mut sim, "waraxe_blood_rush_t1", 1, 1, 0);
    let names = resolve(&mut sim);
    assert_eq!(sim.combat.actor(1).unwrap().message, "Charge blocked");
    assert_eq!(sim.combat.actor(1).unwrap().hp, 101);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);
    assert!(sim.combat.actor(1).unwrap().action.is_none());
    assert!(sim.combat.actor(1).unwrap().suspended_action.is_none());
    assert!(names.iter().any(|name| *name == "combat.action_cancelled"));
}
#[test]
fn blood_rush_effect_is_queued_after_lethal_damage() {
    let mut sim = duel();
    sim.combat.actor_mut(2).unwrap().hp = 1;
    start(&mut sim, "waraxe_blood_rush_t1", 1, 1, 0);
    let names = resolve(&mut sim);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 0);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("blood_rush")
            .is_some()
    );
    let damage = names
        .iter()
        .position(|name| *name == "combat.damage_requested")
        .unwrap();
    let effect = names
        .iter()
        .position(|name| *name == "combat.effect_apply_requested")
        .unwrap();
    assert!(damage < effect);
}

#[test]
fn hero_update_follows_the_current_manual_edge() {
    let mut sim = sim();
    assert_eq!(
        sim.world.spawn(1, "town"),
        crate::game::services::world::WorldResult::Spawned
    );
    let spawn = sim.world.snapshot(1).unwrap().position;
    let destination = crate::game::models::position::WorldPosition::new(spawn.x + 5000, spawn.y);
    assert_eq!(
        sim.world.move_to(1, destination, 1),
        crate::game::services::world::WorldResult::Accepted
    );
    sim.world.advance(1, 2);
    let edge = sim.world.location(1).unwrap();
    assert_ne!(edge.end, edge.start);
    let mut actor = Combatant::new_hero(1, "Hero", Some(edge.start));
    actor.region = Some("town".to_string());
    actor.heading = (1, 0);
    actor.has_heading = true;
    actor.heading_tick = 1;
    sim.combat.insert_actor(actor);
    sim.tick = 20;
    run(
        &mut sim,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }),
    );
    assert_eq!(
        sim.combat.actor(1).unwrap().heading,
        (edge.end.x - edge.start.x, edge.end.y - edge.start.y)
    );
}
#[test]
fn gear_use_fallback_heading_does_not_mark_it_established() {
    let mut sim = duel_pair();
    super::use_gear_skill::handle(&mut sim, ConnId(1), 1, 0, 7, 9, None).unwrap();
    let actor = sim.combat.actor(1).unwrap();
    assert_eq!(actor.heading, (7, 9));
    assert!(!actor.has_heading);
    assert_eq!(actor.heading_tick, 0);
}

#[test]
fn gear_use_rejects_slot_zero_without_starting_an_action() {
    let mut sim = duel_pair();
    sim.combat
        .actor_mut(1)
        .unwrap()
        .abilities
        .insert(0, "auto_attack_longsword_t1".to_string());
    super::use_gear_skill::handle(&mut sim, ConnId(1), 1, 0, 7, 9, Some(-2)).unwrap();
    let actor = sim.combat.actor(1).unwrap();
    assert!(sim.sessions[&ConnId(1)].rejected);
    assert!(actor.action.is_none());
    assert_eq!(actor.heading, (7, 9));
    assert_eq!(actor.message, "");
}

#[test]
fn every_packet_clears_rejection_before_the_transfer_gate() {
    let mut sim = duel_pair();
    {
        let session = sim.sessions.get_mut(&ConnId(1)).unwrap();
        session.transferring = true;
        session.rejected = true;
    }
    let _ = dispatch(
        &mut sim,
        Event::Combat(CombatEvent::UseGearSkillRequested {
            conn: ConnId(1),
            sequence: 2,
            slot: 1,
            dx: 0,
            dz: 0,
            target: None,
        }),
    )
    .unwrap();
    let session = &sim.sessions[&ConnId(1)];
    assert!(session.transferring);
    assert!(!session.rejected);
}

fn packets_of_type<'a>(
    packets: &'a [crate::protocol::Packet],
    kind: crate::protocol::MessageType,
) -> Vec<&'a crate::protocol::Packet> {
    packets
        .iter()
        .filter(|packet| packet.message_type == kind)
        .collect()
}

#[test]
fn region_snapshots_are_shared_between_sessions() {
    let mut sim = sim();
    for (conn, id, name) in [(1, 1, "Left"), (2, 2, "Right")] {
        add_active_hero(&mut sim, id, "wetlands");
        let mut actor = Combatant::new_hero(id, name.to_string(), Some(Point::new(0, 0, 0)));
        actor.region = Some("wetlands".to_string());
        sim.combat.insert_actor(actor);
        let mut session = Session::new(
            ConnId(conn),
            1,
            "user".to_string(),
            id,
            name.to_string(),
            "wetlands".to_string(),
            0,
        );
        session.initial = false;
        sim.sessions.insert(ConnId(conn), session);
    }
    let spec = sim.monsters.due("wetlands", 0).into_iter().next().unwrap();
    let definition = sim.catalogs.combat.monster(&spec.species).unwrap().clone();
    let mut monster = Combatant::from_monster(spec.id, &definition, Some(spec.point));
    monster.region = Some("wetlands".to_string());
    sim.combat.insert_actor(monster);
    let event = crate::game::models::combat::CombatEvent {
        kind: "swing".to_string(),
        from: 1,
        to: 2,
        key: "test_ability".to_string(),
        amount: 0,
    };
    sim.frame_events
        .insert("wetlands".to_string(), vec![event.clone()]);
    let (out_a, mut packets_a) = tokio::sync::mpsc::unbounded_channel();
    let (out_b, mut packets_b) = tokio::sync::mpsc::unbounded_channel();
    sim.registry.register(ConnId(1), out_a);
    sim.registry.register(ConnId(2), out_b);
    crate::events::handlers::tick::handle(
        &mut sim,
        TickEvent::CombatFrames {
            tick: 20,
            moving: Vec::new(),
        },
    )
    .unwrap();
    let collect = |packets: &mut tokio::sync::mpsc::UnboundedReceiver<
        crate::protocol::net::registry::Outbound,
    >| {
        let mut result = Vec::new();
        while let Ok(out) = packets.try_recv() {
            if let crate::protocol::net::registry::Outbound::Message { .. } = &out {
                result.push(out.into_packet());
            }
        }
        result
    };
    let first = collect(&mut packets_a);
    let second = collect(&mut packets_b);
    let first_monsters = packets_of_type(&first, crate::protocol::MessageType::MonsterSnapshot);
    let second_monsters = packets_of_type(&second, crate::protocol::MessageType::MonsterSnapshot);
    assert_eq!(first_monsters.len(), 1);
    assert_eq!(second_monsters.len(), 1);
    assert_eq!(first_monsters[0].payload, second_monsters[0].payload);
    assert_eq!(first_monsters[0].payload[8..10], 1_u16.to_be_bytes());
    let first_snapshot = first
        .iter()
        .find(|packet| {
            packet.message_type == crate::protocol::MessageType::EntityPositionCorrection
        })
        .unwrap();
    assert_eq!(first_snapshot.payload.len(), 15 + 2 * 17);
    assert_eq!(first_snapshot.payload[13..15], 2_u16.to_be_bytes());
    assert!(
        !first
            .iter()
            .any(|packet| packet.message_type == crate::protocol::MessageType::EnterWorldSnapshot)
    );
    let first_frames = packets_of_type(&first, crate::protocol::MessageType::CombatUpdate);
    let second_frames = packets_of_type(&second, crate::protocol::MessageType::CombatUpdate);
    assert_eq!(first_frames.len(), 1);
    assert_eq!(second_frames.len(), 1);
    for frame in [first_frames[0], second_frames[0]] {
        let value = crate::protocol::messages::test_decode::combat_frame(&frame.payload).unwrap();
        assert_eq!(value["events"], serde_json::json!([event]));
    }
}

#[test]
fn monster_tiers_go_only_to_clients_that_ask_and_again_after_an_edit() {
    use crate::content::roster::{Roster, default_path};
    let mut sim = duel_pair();
    let data = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("data");
    let combat = sim
        .catalogs
        .combat
        .with_roster(
            Roster::load(default_path(&data)).unwrap(),
            &sim.catalogs.monsters,
            &sim.catalogs.items,
        )
        .unwrap();
    sim.catalogs = std::sync::Arc::new(crate::content::Catalogs {
        combat: std::sync::Arc::new(combat),
        items: sim.catalogs.items.clone(),
        monsters: sim.catalogs.monsters.clone(),
        quests: sim.catalogs.quests.clone(),
    });
    for session in sim.sessions.values_mut() {
        session.initial = false;
    }
    let frames = |sim: &mut Sim, tick| {
        let mut outs = Vec::new();
        for conn in [ConnId(1), ConnId(2)] {
            let (out, packets) = tokio::sync::mpsc::unbounded_channel();
            sim.registry.register(conn, out);
            outs.push(packets);
        }
        crate::events::handlers::tick::handle(
            sim,
            TickEvent::CombatFrames {
                tick,
                moving: Vec::new(),
            },
        )
        .unwrap();
        outs.into_iter()
            .map(|mut packets| {
                let mut result = Vec::new();
                while let Ok(out) = packets.try_recv() {
                    if let crate::protocol::net::registry::Outbound::Message { .. } = &out {
                        let packet = out.into_packet();
                        if packet.message_type == crate::protocol::MessageType::MonsterTiers {
                            result.push(packet.payload);
                        }
                    }
                }
                result
            })
            .collect::<Vec<_>>()
    };
    assert!(frames(&mut sim, 5).iter().all(Vec::is_empty));
    dispatch(
        &mut sim,
        Event::Session(crate::events::SessionEvent::MonsterTiersRequested {
            conn: ConnId(1),
            sequence: 9,
        }),
    )
    .unwrap();
    assert_eq!(sim.sessions[&ConnId(1)].ack, 9);
    let sent = frames(&mut sim, 10);
    assert_eq!((sent[0].len(), sent[1].len()), (1, 0));
    let rows = crate::protocol::messages::test_decode::monster_tiers(&sent[0][0]).unwrap();
    let roster = sim.catalogs.combat.roster();
    assert_eq!(rows.len(), roster.monsters().len());
    assert_eq!(
        rows["kharoz"],
        (roster.row("kharoz").unwrap().tier as u8, 1)
    );
    assert_eq!(rows["bee"].1, 0);
    assert!(frames(&mut sim, 15).iter().all(Vec::is_empty));
    // A panel edit raises the revision, which looks like a stale one here.
    sim.sessions.get_mut(&ConnId(1)).unwrap().tier_revision = Some(0);
    assert_eq!(frames(&mut sim, 20)[0].len(), 1);
}

#[test]
fn item_rules_go_only_to_clients_that_ask_and_again_after_an_edit() {
    let mut sim = duel_pair();
    for session in sim.sessions.values_mut() {
        session.initial = false;
    }
    let frames = |sim: &mut Sim, tick| {
        let queues = [ConnId(1), ConnId(2)].map(|conn| {
            let (out, packets) = tokio::sync::mpsc::unbounded_channel();
            sim.registry.register(conn, out);
            packets
        });
        let moving = Vec::new();
        crate::events::handlers::tick::handle(sim, TickEvent::CombatFrames { tick, moving })
            .unwrap();
        queues
            .into_iter()
            .map(|mut packets| {
                let mut found = Vec::new();
                while let Ok(out) = packets.try_recv() {
                    if let crate::protocol::net::registry::Outbound::Message { .. } = &out {
                        let packet = out.into_packet();
                        if packet.message_type == crate::protocol::MessageType::ItemRules {
                            found.push(packet.payload);
                        }
                    }
                }
                found
            })
            .collect::<Vec<_>>()
    };
    assert!(frames(&mut sim, 5).iter().all(Vec::is_empty));
    dispatch(
        &mut sim,
        Event::Session(crate::events::SessionEvent::ItemRulesRequested {
            conn: ConnId(1),
            sequence: 9,
        }),
    )
    .unwrap();
    let sent = frames(&mut sim, 10);
    assert_eq!((sent[0].len(), sent[1].len()), (1, 0));
    let wings = b"relic_kharoz\x05";
    assert!(sent[0][0].windows(wings.len()).any(|part| part == wings));
    assert!(frames(&mut sim, 15).iter().all(Vec::is_empty));
    let rules = crate::content::items::ItemRules {
        no_destroy: true,
        no_trade: true,
        no_sell: true,
        contraband: false,
    };
    sim.catalogs.items.set_test_rules("relic_kharoz", rules);
    let sent = frames(&mut sim, 20);
    let wings = b"relic_kharoz\x07";
    assert!(sent[0][0].windows(wings.len()).any(|part| part == wings));
}

#[test]
fn monster_roster_ticks_at_five_hertz() {
    let mut sim = sim();
    add_active_hero(&mut sim, 1, "wetlands");
    let mut actor = Combatant::new_hero(1, "Solo".to_string(), Some(Point::new(0, 0, 0)));
    actor.region = Some("wetlands".to_string());
    sim.combat.insert_actor(actor);
    let mut session = Session::new(
        ConnId(1),
        1,
        "user".to_string(),
        1,
        "Solo".to_string(),
        "wetlands".to_string(),
        0,
    );
    session.initial = false;
    sim.sessions.insert(ConnId(1), session);
    let spec = sim.monsters.due("wetlands", 0).into_iter().next().unwrap();
    let definition = sim.catalogs.combat.monster(&spec.species).unwrap().clone();
    let mut monster = Combatant::from_monster(spec.id, &definition, Some(spec.point));
    monster.region = Some("wetlands".to_string());
    sim.combat.insert_actor(monster);
    let (out, mut packets) = tokio::sync::mpsc::unbounded_channel();
    sim.registry.register(ConnId(1), out);
    let collect = |packets: &mut tokio::sync::mpsc::UnboundedReceiver<
        crate::protocol::net::registry::Outbound,
    >| {
        let mut result = Vec::new();
        while let Ok(out) = packets.try_recv() {
            if let crate::protocol::net::registry::Outbound::Message { .. } = &out {
                result.push(out.into_packet());
            }
        }
        result
    };
    crate::events::handlers::tick::handle(
        &mut sim,
        TickEvent::CombatFrames {
            tick: 10,
            moving: Vec::new(),
        },
    )
    .unwrap();
    let early = collect(&mut packets);
    assert!(
        !early
            .iter()
            .any(|packet| packet.message_type == crate::protocol::MessageType::MonsterSnapshot)
    );
    crate::events::handlers::tick::handle(
        &mut sim,
        TickEvent::CombatFrames {
            tick: 20,
            moving: Vec::new(),
        },
    )
    .unwrap();
    let due = collect(&mut packets);
    assert_eq!(
        packets_of_type(&due, crate::protocol::MessageType::MonsterSnapshot).len(),
        1
    );
}

#[test]
fn clients_learn_their_account_type_on_joining_and_when_it_changes() {
    use crate::protocol::MessageType;
    use crate::protocol::net::registry::Outbound;
    let mut sim = sim();
    add_active_hero(&mut sim, 1, "town");
    sim.store
        .connect()
        .unwrap()
        .execute(
            "INSERT OR IGNORE INTO accounts(id,username,password) VALUES(1,'user','x')",
            [],
        )
        .unwrap();
    sim.inventories.insert(1, Inventory::new(1, Bag::default()));
    let mut session = Session::new(
        ConnId(1),
        1,
        "user".to_string(),
        1,
        "Left".to_string(),
        "town".to_string(),
        0,
    );
    session.initial = true;
    sim.sessions.insert(ConnId(1), session);
    let (out, mut packets) = tokio::sync::mpsc::unbounded_channel();
    sim.registry.register(ConnId(1), out);
    let mut roles = || {
        let mut result = Vec::new();
        while let Ok(out) = packets.try_recv() {
            if let Outbound::Message { .. } = &out {
                let packet = out.into_packet();
                if packet.message_type == MessageType::SocialUpdate {
                    let update =
                        crate::protocol::messages::test_decode::social_update(&packet.payload)
                            .unwrap();
                    if update["type"] == "account" {
                        result.push(update["gm"].as_bool().unwrap());
                    }
                }
            }
        }
        result
    };
    for tick in [5, 10] {
        crate::events::handlers::tick::handle(
            &mut sim,
            TickEvent::CombatFrames {
                tick,
                moving: Vec::new(),
            },
        )
        .unwrap();
    }
    assert_eq!(roles(), vec![false], "told once, on joining");
    for (account, role) in [(1, "gm"), (1, "player"), (1, "king"), (9_999, "gm")] {
        let (reply, _answer) = tokio::sync::oneshot::channel();
        crate::events::handlers::admin::handle(
            &mut sim,
            crate::events::admin::AdminEvent::SetRole {
                account,
                role: role.to_string(),
                reply,
            },
        )
        .unwrap();
    }
    assert_eq!(roles(), vec![true, false]);
}

#[test]
fn initial_frames_update_sessions_in_place_and_announce_peers() {
    let mut sim = sim();
    for (conn, id, name) in [(1, 1, "Left"), (2, 2, "Right")] {
        add_active_hero(&mut sim, id, "town");
        sim.inventories
            .insert(id, Inventory::new(id, Bag::default()));
        let mut actor = Combatant::new_hero(id, name.to_string(), Some(Point::new(0, 0, 0)));
        actor.region = Some("town".to_string());
        sim.combat.insert_actor(actor);
        let mut session = Session::new(
            ConnId(conn),
            1,
            "user".to_string(),
            id,
            name.to_string(),
            "town".to_string(),
            0,
        );
        session.initial = true;
        sim.sessions.insert(ConnId(conn), session);
    }
    let (out_a, mut packets_a) = tokio::sync::mpsc::unbounded_channel();
    let (out_b, mut packets_b) = tokio::sync::mpsc::unbounded_channel();
    sim.registry.register(ConnId(1), out_a);
    sim.registry.register(ConnId(2), out_b);
    crate::events::handlers::tick::handle(
        &mut sim,
        TickEvent::CombatFrames {
            tick: 5,
            moving: Vec::new(),
        },
    )
    .unwrap();
    assert_eq!(
        sim.sessions.keys().copied().collect::<Vec<_>>(),
        vec![ConnId(1), ConnId(2)]
    );
    for (conn, id) in [(1, 1), (2, 2)] {
        let session = &sim.sessions[&ConnId(conn)];
        assert!(!session.initial);
        assert_eq!(session.bag_rev, sim.inventories[&id].revision());
    }
    let collect = |packets: &mut tokio::sync::mpsc::UnboundedReceiver<
        crate::protocol::net::registry::Outbound,
    >| {
        let mut result = Vec::new();
        while let Ok(out) = packets.try_recv() {
            if let crate::protocol::net::registry::Outbound::Message { .. } = &out {
                result.push(out.into_packet());
            }
        }
        result
    };
    for packets in [collect(&mut packets_a), collect(&mut packets_b)] {
        let kinds: Vec<_> = packets.iter().map(|packet| packet.message_type).collect();
        assert!(kinds.contains(&crate::protocol::MessageType::EquipmentUpdate));
        assert!(kinds.contains(&crate::protocol::MessageType::InventoryUpdate));
        assert!(kinds.contains(&crate::protocol::MessageType::EnterWorldSnapshot));
        assert!(!kinds.contains(&crate::protocol::MessageType::EntityPositionCorrection));
    }
}

#[test]
fn combat_replies_flush_on_the_next_five_tick_frame() {
    let mut sim = duel_pair();
    let (out, mut packets) = tokio::sync::mpsc::unbounded_channel();
    sim.registry.register(ConnId(1), out);
    sim.sessions.get_mut(&ConnId(1)).unwrap().initial = false;
    let mut frame = |sim: &mut Sim, tick: u64| {
        crate::events::handlers::tick::handle(
            sim,
            TickEvent::CombatFrames {
                tick,
                moving: Vec::new(),
            },
        )
        .unwrap();
        let mut kinds = Vec::new();
        while let Ok(out) = packets.try_recv() {
            if let crate::protocol::net::registry::Outbound::Message { .. } = &out {
                kinds.push(out.into_packet().message_type);
            }
        }
        kinds
    };
    let kinds = frame(&mut sim, 5);
    assert!(!kinds.contains(&crate::protocol::MessageType::CombatUpdate));
    super::attack_target::handle(&mut sim, ConnId(1), 2, 2).unwrap();
    assert!(sim.combat_replies.contains(&ConnId(1)));
    let kinds = frame(&mut sim, 5);
    assert!(kinds.contains(&crate::protocol::MessageType::CombatUpdate));
    assert!(sim.combat_replies.is_empty());
}

#[test]
fn unchanged_combat_frames_skip_periodic_resends() {
    let mut sim = duel_pair();
    for id in [1, 2] {
        sim.combat.actor_mut(id).unwrap().region = Some("town".to_string());
    }
    sim.sessions.get_mut(&ConnId(1)).unwrap().initial = false;
    let (out, mut packets) = tokio::sync::mpsc::unbounded_channel();
    sim.registry.register(ConnId(1), out);
    let mut frame = |sim: &mut Sim, tick: u64| {
        sim.tick = tick;
        crate::events::handlers::tick::handle(
            sim,
            TickEvent::CombatFrames {
                tick,
                moving: Vec::new(),
            },
        )
        .unwrap();
        let mut result = Vec::new();
        while let Ok(out) = packets.try_recv() {
            if let crate::protocol::net::registry::Outbound::Message { .. } = &out {
                let packet = out.into_packet();
                if packet.message_type == crate::protocol::MessageType::CombatUpdate {
                    result.push(packet);
                }
            }
        }
        result
    };
    let first = frame(&mut sim, 10);
    assert_eq!(first.len(), 1);
    let decoded = crate::protocol::messages::test_decode::combat_frame(&first[0].payload).unwrap();
    assert_eq!(decoded["resourcesPresent"], serde_json::json!(true));
    assert_eq!(decoded["resources"], serde_json::json!([]));
    assert!(frame(&mut sim, 20).is_empty());
    sim.combat.actor_mut(1).unwrap().hp -= 1;
    let changed = frame(&mut sim, 30);
    assert_eq!(changed.len(), 1);
    let decoded =
        crate::protocol::messages::test_decode::combat_frame(&changed[0].payload).unwrap();
    assert_eq!(decoded["resourcesPresent"], serde_json::json!(false));
    assert!(frame(&mut sim, 40).is_empty());
    assert!(frame(&mut sim, 100).is_empty());
    let heartbeat = frame(&mut sim, 500);
    assert_eq!(heartbeat.len(), 1);
    let decoded =
        crate::protocol::messages::test_decode::combat_frame(&heartbeat[0].payload).unwrap();
    assert_eq!(decoded["resourcesPresent"], serde_json::json!(false));
}

#[test]
fn auto_attack_due_retries_until_next_attack_elapses() {
    let mut sim = duel();
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.abilities
            .insert(0, "auto_attack_longsword_t1".to_string());
        hero.next_attack = 50;
    }
    sim.tick = 10;
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::AutoAttackDue {
        actor: 1,
        target: 2,
        generation: 0,
    }));
    drain(&mut sim, &mut engine, 10);
    assert!(sim.combat.actor(1).unwrap().action.is_none());
    assert!(
        engine.pending() > 0,
        "the future auto attack must stay queued"
    );

    sim.tick = 15;
    drain(&mut sim, &mut engine, 15);
    assert!(sim.combat.actor(1).unwrap().action.is_none());
    assert!(engine.pending() > 0, "the auto attack retried too early");

    sim.tick = 50;
    drain(&mut sim, &mut engine, 50);
    assert!(sim.combat.actor(1).unwrap().action.is_some());
}

#[test]
fn rooted_hero_can_dash_but_cannot_blink() {
    let mut sim = sim();
    assert_eq!(
        sim.world.spawn(1, "town"),
        crate::game::services::world::WorldResult::Spawned
    );
    let spawn = sim.world.snapshot(1).unwrap().position;
    let mut hero = Combatant::new_hero(1, "Hero", Some(spawn));
    hero.region = Some("town".to_string());
    sim.combat.insert_actor(hero);
    sim.sessions.insert(
        ConnId(1),
        Session::new(
            ConnId(1),
            1,
            "user".to_string(),
            1,
            "Hero".to_string(),
            "town".to_string(),
            0,
        ),
    );
    apply_effect(&mut sim, 1, 1, "nature_root", 1, 1);
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.abilities.insert(1, "lboots_dash_t1".to_string());
        hero.abilities.insert(2, "shoes_blink_t1".to_string());
        hero.item_uids.insert(1, 77);
        hero.item_uids.insert(2, 78);
    }
    super::use_gear_skill::handle(&mut sim, ConnId(1), 1, 1, 1, 0, None).unwrap();
    assert!(
        !sim.sessions[&ConnId(1)].rejected,
        "{}",
        sim.combat.actor(1).unwrap().message
    );
    assert_ne!(sim.combat.actor(1).unwrap().message, "Rooted");
    sim.combat.actor_mut(1).unwrap().gcd_until = 0;

    super::use_gear_skill::handle(&mut sim, ConnId(1), 2, 2, 1, 0, None).unwrap();
    assert!(sim.sessions[&ConnId(1)].rejected);
    assert_eq!(sim.combat.actor(1).unwrap().message, "Rooted");
}

#[test]
fn instant_gear_use_commits_before_the_packet_handler_returns() {
    let mut sim = duel_pair();
    sim.tick = 1;
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.abilities.insert(1, "coif_cleanse_t1".to_string());
        hero.item_uids.insert(1, 88);
    }
    let events = super::use_gear_skill::handle(&mut sim, ConnId(1), 1, 1, 0, 0, None).unwrap();
    let hero = sim.combat.actor(1).unwrap();
    assert!(!sim.sessions[&ConnId(1)].rejected);
    assert_eq!(hero.gcd_until, 51);
    assert_eq!(hero.item_cooldowns.get(&88), Some(&1201));
    assert!(hero.action.is_none(), "zero-duration actions leave no cast");
    assert!(
        !events.iter().any(|event| matches!(
            event,
            Event::Combat(
                CombatEvent::ActionStarted { .. }
                    | CombatEvent::ActionCommitted { .. }
                    | CombatEvent::ActionResolved { .. }
            )
        )),
        "immediate action phases must not stay queued for the tick"
    );
}

#[test]
fn instant_gear_use_restores_the_running_windup_before_returning() {
    let mut sim = duel();
    sim.sessions.insert(
        ConnId(1),
        Session::new(
            ConnId(1),
            1,
            "user".to_string(),
            1,
            "Hero".to_string(),
            "town".to_string(),
            0,
        ),
    );
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.abilities.insert(1, "round_bash_t1".to_string());
        hero.abilities.insert(2, "coif_cleanse_t1".to_string());
        hero.item_uids.insert(1, 81);
        hero.item_uids.insert(2, 82);
    }
    super::use_gear_skill::handle(&mut sim, ConnId(1), 1, 1, 0, 0, None).unwrap();
    let windup_action = sim.combat.actor(1).unwrap().action.clone().unwrap();
    let windup_id = windup_action.id;
    assert_eq!(windup_action.ability_key, "round_bash_t1");

    sim.tick = 1;
    super::use_gear_skill::handle(&mut sim, ConnId(1), 2, 2, 0, 0, None).unwrap();
    assert!(!sim.sessions[&ConnId(1)].rejected);
    let hero = sim.combat.actor(1).unwrap();
    let action = hero.action.as_ref().unwrap();
    assert_eq!(action.ability_key, "round_bash_t1");
    assert_eq!(action.id, windup_id);
    assert!(!action.resolved);
    assert!(hero.suspended_action.is_none());
    assert_eq!(hero.gcd_until, 51);
    assert_eq!(hero.item_cooldowns.get(&82), Some(&1201));
}

#[test]
fn auto_attack_due_cancels_when_the_target_died() {
    let mut sim = duel();
    sim.combat.actor_mut(2).unwrap().hp = 0;
    run(
        &mut sim,
        Event::Combat(CombatEvent::AutoAttackDue {
            actor: 1,
            target: 2,
            generation: 0,
        }),
    );
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.target.is_none());
    assert!(hero.action.is_none());
}

#[test]
fn auto_attack_due_retries_after_the_gcd() {
    let mut sim = duel();
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.abilities
            .insert(0, "auto_attack_longsword_t1".to_string());
        hero.gcd_until = 5;
    }
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::AutoAttackDue {
        actor: 1,
        target: 2,
        generation: 0,
    }));
    drain(&mut sim, &mut engine, 0);
    assert!(sim.combat.actor(1).unwrap().action.is_none());
    assert!(engine.pending() > 0, "the blocked auto attack must retry");

    sim.tick = 5;
    drain(&mut sim, &mut engine, 5);
    assert!(sim.combat.actor(1).unwrap().action.is_some());
}

#[test]
fn auto_attack_due_gives_up_only_after_the_chase_keeps_failing() {
    let mut sim = duel();
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.abilities
            .insert(0, "auto_attack_longsword_t1".to_string());
    }
    sim.combat.actor_mut(2).unwrap().point = Some(Point::new(10_000, 0, 0));
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::AutoAttackDue {
        actor: 1,
        target: 2,
        generation: 0,
    }));
    for tick in 0..=250 {
        sim.tick = tick;
        drain(&mut sim, &mut engine, tick);
        if tick == 150 {
            assert_eq!(sim.combat.actor(1).unwrap().target, Some(2));
        }
    }
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.target.is_none());
    assert!(hero.action.is_none());
    assert_eq!(hero.message, "No clear approach");
}

#[test]
fn hero_update_target_failure_clears_inspection_and_target() {
    let mut sim = duel();
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.inspected = Some(2);
        hero.pending_skill = Some(1);
    }
    sim.combat.actor_mut(2).unwrap().hp = 0;
    run(
        &mut sim,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }),
    );
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.target.is_none());
    assert!(hero.inspected.is_none());
    assert!(hero.pending_skill.is_none());
}

#[test]
fn hero_update_does_not_start_the_basic_attack_itself() {
    let mut sim = duel();
    sim.combat
        .actor_mut(1)
        .unwrap()
        .abilities
        .insert(0, "auto_attack_longsword_t1".to_string());
    run(
        &mut sim,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }),
    );
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.target, Some(2));
    assert!(hero.action.is_none());
}

#[test]
fn revival_keeps_the_heroes_combat_state() {
    let mut sim = duel();
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.dead = true;
        hero.hp = 0;
        hero.revive_at = sim.tick;
        hero.target = Some(2);
        hero.inspected = Some(2);
        hero.pending_skill = Some(1);
        hero.engaged_until = 500;
        hero.foes.insert(2, 500);
    }
    run(
        &mut sim,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }),
    );
    let hero = sim.combat.actor(1).unwrap();
    assert!(!hero.dead);
    assert_eq!(hero.hp, hero.max_hp());
    assert_eq!(hero.target, Some(2));
    assert_eq!(hero.inspected, Some(2));
    assert_eq!(hero.pending_skill, Some(1));
    assert_eq!(hero.engaged_until, 500);
    assert_eq!(hero.foes.get(&2), Some(&500));
}

#[test]
fn rooted_hero_clears_a_manual_movement_owner() {
    let mut sim = sim();
    assert_eq!(
        sim.world.spawn(1, "town"),
        crate::game::services::world::WorldResult::Spawned
    );
    let spawn = sim.world.snapshot(1).unwrap().position;
    let destination = crate::game::models::position::WorldPosition::new(spawn.x + 5000, spawn.y);
    assert_eq!(
        sim.world.move_to(1, destination, 1),
        crate::game::services::world::WorldResult::Accepted
    );
    let mut actor = Combatant::new_hero(1, "Hero", Some(Point::new(spawn.x, spawn.y, 0)));
    actor.region = Some("town".to_string());
    sim.combat.insert_actor(actor);
    apply_effect(&mut sim, 1, 1, "nature_root", 1, 1);
    run(
        &mut sim,
        Event::Combat(CombatEvent::HeroUpdateDue { actor: 1 }),
    );
    let snapshot = sim.world.snapshot(1).unwrap();
    assert_eq!(
        snapshot.owner,
        crate::game::models::movement::MovementOwner::None
    );
    assert!(!snapshot.moving);
}

#[test]
fn down_cancels_attackers_and_retains_passive_carriers() {
    let mut sim = duel_pair();
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.target = Some(2);
        hero.inspected = Some(2);
        hero.pending_skill = Some(1);
    }
    start(&mut sim, "rend_t1", 1, 1, 100);
    apply_effect(&mut sim, 2, 1, "guard_cut", 1, 1);
    apply_effect(&mut sim, 2, 1, "sunward_amulet_t1", 1, 1);
    {
        let other = sim.combat.actor_mut(2).unwrap();
        other.target = Some(1);
        other.inspected = Some(1);
        other.pending_skill = Some(1);
    }
    run(
        &mut sim,
        Event::Combat(CombatEvent::Defeated {
            actor: 1,
            killer: Some(2),
            from_effect: false,
        }),
    );
    let fallen = sim.combat.actor(1).unwrap();
    assert!(fallen.dead);
    assert_eq!(fallen.hp, 0);
    assert_eq!(fallen.revive_at, 300);
    assert!(fallen.target.is_none());
    assert!(fallen.inspected.is_none());
    assert!(fallen.pending_skill.is_none());
    assert!(fallen.action.is_none());
    assert!(fallen.suspended_action.is_none());
    assert!(fallen.effects.find_by_key("guard_cut").is_none());
    assert!(fallen.effects.find_by_key("sunward_amulet_t1").is_some());
    let other = sim.combat.actor(2).unwrap();
    assert!(other.target.is_none());
    assert!(other.inspected.is_none());
    assert!(other.pending_skill.is_none());
}

#[test]
fn expired_invitation_without_the_other_hero_uses_the_generic_duel_message() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.opponent = Some(99);
        hero.invited = true;
        hero.expires = 0;
    }
    run(
        &mut sim,
        Event::Combat(CombatEvent::DuelEndRequested {
            actor: 1,
            outcome: DuelOutcome::InvitationExpired,
        }),
    );
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.message, "Duel ended");
    assert_eq!(hero.opponent, None);
}

#[test]
fn dragon_ward_caps_non_direct_hits_and_warns_direct_attackers() {
    let mut sim = raid_sim();
    raid_monster(&mut sim, 50, "black_dragon", Point::new(0, 0, 0));
    raid_hero(&mut sim, 1, Point::new(10, 0, 0));
    let boss = sim.combat.actor_mut(50).unwrap();
    boss.original_max_hp = 1000;
    boss.hp = 1000;

    let capped = raid::adjust_damage(&mut sim.combat, &sim.world, 10, 1, 50, 400, false);
    assert_eq!(capped, 90);
    assert_eq!(sim.combat.actor(50).unwrap().hp, 1000);
    assert_eq!(sim.combat.actor(1).unwrap().message, "");

    let reduced = raid::adjust_damage(&mut sim.combat, &sim.world, 10, 1, 50, 950, true);
    assert_eq!(reduced, 900);
    assert_eq!(
        sim.combat.actor(1).unwrap().message,
        "Obsidian ward \u{b7} 1/10 living attackers in the chamber within 60s"
    );
    assert!(!sim.combat.raid.ward_broken);
}

#[test]
fn dragon_ward_breaks_after_ten_living_chamber_attackers() {
    let mut sim = raid_sim();
    raid_monster(&mut sim, 50, "black_dragon", Point::new(0, 0, 0));
    for id in 1..=10 {
        raid_hero(&mut sim, id, Point::new(id as i32 * 10, 0, 0));
    }
    let boss = sim.combat.actor_mut(50).unwrap();
    boss.original_max_hp = 1000;
    boss.hp = 1000;

    for id in 1..=9 {
        raid::adjust_damage(&mut sim.combat, &sim.world, 10, id, 50, 1, true);
    }
    assert_eq!(sim.combat.raid.contributors.len(), 9);
    let result = raid::adjust_damage(&mut sim.combat, &sim.world, 10, 10, 50, 950, true);
    assert_eq!(result, 950);
    assert!(sim.combat.raid.ward_broken);
    for id in 1..=10 {
        assert_eq!(
            sim.combat.actor(id).unwrap().message,
            "The obsidian ward shatters!"
        );
    }
    let capped = raid::adjust_damage(&mut sim.combat, &sim.world, 10, 1, 50, 400, false);
    assert_eq!(capped, 90);
}

#[test]
fn black_dragon_rotates_casts_and_resolves_at_impact() {
    let mut sim = raid_sim();
    sim.monsters.set_awakened("dragon_lair", true);
    sim.combat.raid.ready_ms = i64::MAX;
    let boss_id = population_raid_monster(&mut sim, "black_dragon");
    let point = sim.combat.actor(boss_id).unwrap().point.unwrap();
    raid_hero(&mut sim, 1, point);
    sim.combat.actor_mut(boss_id).unwrap().target = Some(1);
    sim.tick = 0;
    sim.frame_events.clear();

    let events = super::raid::turn(&mut sim, boss_id).unwrap();
    let cast = sim.combat.raid.casts.get(&boss_id).cloned().unwrap();
    assert_eq!(cast.key, "nullfire");
    assert_eq!(cast.end, 130);
    assert_eq!(sim.combat.actor(boss_id).unwrap().next_attack, 270);
    let swing = sim
        .frame_events
        .get("dragon_lair")
        .and_then(|events| events.last())
        .unwrap();
    assert_eq!(swing.kind, "swing");
    assert_eq!(swing.key, "nullfire");
    run_many(&mut sim, events);

    sim.tick = 130;
    let before = sim.combat.actor(1).unwrap().hp;
    let events = super::raid::turn(&mut sim, boss_id).unwrap();
    assert!(sim.combat.actor(1).unwrap().hp < before);
    let cast = sim.combat.raid.casts.get(&boss_id).unwrap();
    assert_eq!(cast.impact, 0);
    let impact = sim
        .frame_events
        .get("dragon_lair")
        .and_then(|events| events.iter().find(|event| event.kind == "monster_impact"))
        .unwrap();
    assert_eq!(impact.key, "nullfire");
    run_many(&mut sim, events);

    sim.tick = 270;
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    let cast = sim.combat.raid.casts.get(&boss_id).cloned().unwrap();
    assert_eq!(cast.key, "wingstorm");
    assert_eq!(cast.end, 730);
    assert_eq!(sim.combat.actor(boss_id).unwrap().next_attack, 820);
}

#[test]
fn black_dragon_cleanses_and_recovers_after_losing_its_target() {
    let mut sim = raid_sim();
    sim.monsters.set_awakened("dragon_lair", true);
    sim.combat.raid.ready_ms = i64::MAX;
    let boss_id = population_raid_monster(&mut sim, "black_dragon");
    let boss_point = sim.combat.actor(boss_id).unwrap().point.unwrap();
    raid_hero(&mut sim, 1, boss_point);
    raid_hero(
        &mut sim,
        2,
        Point::new(boss_point.x + 50_000, boss_point.y, boss_point.height),
    );
    {
        let boss = sim.combat.actor_mut(boss_id).unwrap();
        boss.home = Some(boss_point);
        boss.leash = 10.0;
        boss.aggro_radius = 20.0;
        boss.target = Some(1);
        boss.stats.set_base(Stat::MaxHp, 1000);
        boss.original_max_hp = 1000;
        boss.hp = 200;
    }
    sim.tick = 0;
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    assert!(sim.combat.raid.casts.contains_key(&boss_id));
    let _ = apply_effect(&mut sim, 1, boss_id, "chilled", 1, 1);
    assert!(
        sim.combat
            .actor(boss_id)
            .unwrap()
            .effects
            .find_by_key("chilled")
            .is_some()
    );

    sim.combat.actor_mut(1).unwrap().hp = 0;
    sim.combat.actor_mut(1).unwrap().dead = true;
    sim.tick = 7;
    let _ = super::monster_decide_due::handle(&mut sim, boss_id).unwrap();
    let boss = sim.combat.actor(boss_id).unwrap();
    assert_eq!(boss.target, None);
    assert!(boss.recovering());
    assert!(boss.effects.entries().iter().all(|effect| effect.carrier));
    assert!(!sim.combat.raid.casts.contains_key(&boss_id));

    for (tick, expected) in [(10, 400), (110, 600), (210, 800), (310, 1000)] {
        sim.tick = tick;
        let _ = super::raid::turn(&mut sim, boss_id).unwrap();
        assert_eq!(sim.combat.actor(boss_id).unwrap().hp, expected);
    }
    assert!(!sim.combat.actor(boss_id).unwrap().recovering());
}

#[test]
fn effect_death_clears_the_raid_cast_before_the_frame() {
    let mut sim = raid_sim();
    sim.monsters.set_awakened("dragon_lair", true);
    sim.combat.raid.ready_ms = i64::MAX;
    let boss_id = population_raid_monster(&mut sim, "black_dragon");
    let point = sim.combat.actor(boss_id).unwrap().point.unwrap();
    raid_hero(&mut sim, 1, point);
    sim.combat.actor_mut(boss_id).unwrap().target = Some(1);
    sim.tick = 0;
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    assert!(sim.combat.raid.casts.contains_key(&boss_id));

    sim.combat.raid.ward_broken = true;
    if let Some(boss) = sim.combat.actor_mut(boss_id) {
        boss.hp = 1;
        boss.memory.retain(|memory| {
            !matches!(
                memory,
                crate::game::combat::state::monster::MonsterMemory::Ward { .. }
            )
        });
    }
    let burn_id = apply_effect(&mut sim, 1, boss_id, "burn", 1, 3);
    tick(&mut sim, boss_id, burn_id, 100);
    let boss = sim.combat.actor(boss_id).unwrap();
    assert!(boss.dead);
    assert!(!sim.combat.raid.casts.contains_key(&boss_id));

    let frame = crate::game::combat::frame::build(&mut sim, "dragon_lair", 1, Arc::new(Vec::new()));
    assert!(frame.monsters.get(&boss_id).unwrap().windup.is_none());
}

#[test]
fn stunned_brood_drops_its_windup_while_the_adult_keeps_its_cast() {
    let mut sim = raid_sim();
    sim.monsters.set_awakened("dragon_lair", true);
    sim.combat.raid.ready_ms = i64::MAX;
    let boss_id = population_raid_monster(&mut sim, "black_dragon");
    let point = sim.combat.actor(boss_id).unwrap().point.unwrap();
    raid_monster(&mut sim, 51, "black_dragon_brood_fire", point);
    raid_hero(&mut sim, 1, point);
    sim.combat.actor_mut(51).unwrap().target = Some(1);
    sim.tick = 0;
    let _ = super::raid::turn(&mut sim, 51).unwrap();
    assert_eq!(sim.combat.raid.casts.get(&51).unwrap().key, "breath");

    let stun = sim.catalogs.combat.effect("bonk_stun").unwrap().clone();
    let apply = EffectApply::from_definition(&stun, 1, 51, 1, 1).with_duration_ticks(100);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    assert!(sim.combat.actor(51).unwrap().stunned());
    sim.tick = 5;
    let _ = super::raid::turn(&mut sim, 51).unwrap();
    assert!(!sim.combat.raid.casts.contains_key(&51));

    sim.combat.actor_mut(51).unwrap().effects.clear();
    sim.combat.actor_mut(boss_id).unwrap().target = Some(1);
    sim.tick = 0;
    sim.combat.raid.turns.clear();
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    let end = sim.combat.raid.casts.get(&boss_id).unwrap().end;
    let apply = EffectApply::from_definition(&stun, 1, boss_id, 1, 1).with_duration_ticks(100);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    sim.tick = 5;
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    let cast = sim.combat.raid.casts.get(&boss_id).unwrap();
    assert_eq!(cast.end, end);
    assert_eq!(cast.impact, end);
    assert_eq!(sim.combat.raid.casts.len(), 1);
}

#[test]
fn sleeping_lair_deawakens_and_resets_the_boss() {
    let mut sim = raid_sim();
    sim.monsters.set_awakened("dragon_lair", true);
    sim.combat.raid.ready_ms = i64::MAX;
    let boss_id = population_raid_monster(&mut sim, "black_dragon");
    raid_hero(&mut sim, 1, Point::new(100, 0, 0));
    sim.combat.actor_mut(boss_id).unwrap().target = Some(1);
    sim.combat.actor_mut(boss_id).unwrap().hp = 300;
    sim.combat.raid.casts.insert(
        boss_id,
        crate::game::combat::raid::RaidCast {
            key: "rend".to_string(),
            victim: 1,
            start: 0,
            end: 70,
            reach: 10.0,
            yaw: 0.0,
            impact: 70,
        },
    );
    sim.tick = 5;
    let events = super::raid::tick(&mut sim).unwrap();
    assert!(!sim.monsters.awakened("dragon_lair"));
    let boss = sim.combat.actor(boss_id).unwrap();
    assert!(boss.target.is_none());
    assert!(boss.returning());
    assert!(!boss.retaliating());
    assert!(
        events
            .iter()
            .any(|event| event.name() == "combat.monster_decide_due"),
        "deawakening must wake a decision on the same tick"
    );
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    let boss = sim.combat.actor(boss_id).unwrap();
    assert_eq!(boss.hp, boss.original_max_hp);
    assert!(!sim.combat.raid.casts.contains_key(&boss_id));
}

#[test]
fn lair_stays_awake_for_a_player_outside_the_chamber_and_wakes_inside() {
    let mut sim = raid_sim();
    sim.monsters.set_awakened("dragon_lair", true);
    let boss_id = population_raid_monster(&mut sim, "black_dragon");
    let point = sim.combat.actor(boss_id).unwrap().point.unwrap();
    sim.combat.actor_mut(boss_id).unwrap().target = Some(1);
    sim.combat.actor_mut(boss_id).unwrap().hp = 300;
    raid_hero(&mut sim, 1, point);
    assert_eq!(
        sim.world.spawn(1, "dragon_lair"),
        crate::game::services::world::WorldResult::Spawned
    );
    sim.sessions.insert(
        ConnId(2),
        Session::new(
            ConnId(2),
            1,
            "user".to_string(),
            1,
            "Hero".to_string(),
            "dragon_lair".to_string(),
            0,
        ),
    );

    sim.tick = 5;
    let events = super::raid::tick(&mut sim).unwrap();
    assert!(sim.monsters.awakened("dragon_lair"));
    assert_eq!(sim.combat.actor(boss_id).unwrap().target, Some(1));
    assert!(
        !events
            .iter()
            .any(|event| event.name() == "combat.monster_decide_due")
    );

    sim.world.relocate(1, point);
    sim.monsters.set_awakened("dragon_lair", false);
    sim.tick = 6;
    let events = super::raid::tick(&mut sim).unwrap();
    assert!(sim.monsters.awakened("dragon_lair"));
    assert!(
        events
            .iter()
            .any(|event| event.name() == "combat.monster_decide_due")
    );
}

#[test]
fn ready_adult_calls_brood_and_spawns_them_on_the_next_battle_step() {
    let mut sim = raid_sim();
    sim.monsters.set_awakened("dragon_lair", true);
    sim.combat.raid.ready_ms = 0;
    let boss_id = population_raid_monster(&mut sim, "black_dragon");
    let point = sim.combat.actor(boss_id).unwrap().point.unwrap();
    raid_hero(&mut sim, 1, point);
    sim.combat.actor_mut(boss_id).unwrap().target = Some(1);
    sim.tick = 0;
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    let cast = sim.combat.raid.casts.get(&boss_id).unwrap();
    assert_eq!(cast.key, "call_brood");
    assert_eq!(cast.end, 175);
    assert_eq!(sim.combat.actor(boss_id).unwrap().next_attack, 315);

    sim.tick = 175;
    let events = super::raid::turn(&mut sim, boss_id).unwrap();
    assert_eq!(
        sim.combat.raid.ready_ms,
        i64::try_from(sim.now_ms).unwrap() + raid::COOLDOWN_MS
    );
    assert_eq!(sim.monsters.alive_for("dragon_lair"), 4);
    let spawns: Vec<&Event> = events
        .iter()
        .filter(|event| event.name() == "combat.monster_spawn")
        .collect();
    assert_eq!(spawns.len(), 3);
    for spawn in spawns {
        let Event::Scheduled { at, .. } = spawn else {
            panic!("spawn must be scheduled");
        };
        assert_eq!(*at, 180);
    }
}

#[test]
fn fire_brood_breath_applies_burn_to_a_surviving_hero() {
    let mut sim = raid_sim();
    sim.monsters.set_awakened("dragon_lair", true);
    sim.combat.raid.ready_ms = i64::MAX;
    let boss_id = population_raid_monster(&mut sim, "black_dragon");
    let point = sim.combat.actor(boss_id).unwrap().point.unwrap();
    raid_monster(&mut sim, 51, "black_dragon_brood_fire", point);
    raid_hero(&mut sim, 1, point);
    sim.combat.actor_mut(51).unwrap().target = Some(1);
    sim.tick = 0;
    let _ = super::raid::turn(&mut sim, 51).unwrap();
    assert_eq!(sim.combat.raid.casts.get(&51).unwrap().key, "breath");
    sim.tick = 130;
    let events = super::raid::turn(&mut sim, 51).unwrap();
    assert!(sim.combat.actor(1).unwrap().hp < 500);
    assert_eq!(sim.combat.actor(1).unwrap().count("burn"), 3);
    assert!(
        events
            .iter()
            .any(|event| event.name() == "combat.effect_expire_due")
    );
}

#[test]
fn adult_wingstorm_stuns_surviving_heroes_in_range() {
    let mut sim = raid_sim();
    sim.monsters.set_awakened("dragon_lair", true);
    sim.combat.raid.ready_ms = i64::MAX;
    let boss_id = population_raid_monster(&mut sim, "black_dragon");
    let point = sim.combat.actor(boss_id).unwrap().point.unwrap();
    raid_hero(&mut sim, 1, point);
    sim.combat.actor_mut(boss_id).unwrap().target = Some(1);
    sim.tick = 0;
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    sim.tick = 130;
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    sim.tick = 270;
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    assert_eq!(
        sim.combat.raid.casts.get(&boss_id).unwrap().key,
        "wingstorm"
    );
    sim.tick = 730;
    let _ = super::raid::turn(&mut sim, boss_id).unwrap();
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.hp > 0 && hero.hp < 500);
    assert_eq!(hero.count("bonk_stun"), 1);
}

#[test]
fn target_selection_is_visible_to_the_next_packet_in_the_same_batch() {
    let mut sim = sim();
    let mut hero = Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0)));
    hero.abilities
        .insert(0, "auto_attack_longsword_t1".to_string());
    hero.abilities.insert(1, "bonk_t1".to_string());
    sim.combat.insert_actor(hero);
    let monster = Combatant::new_monster(
        2,
        "dummy",
        "Dummy",
        500,
        0.4,
        Some(Point::new(0, 0, 0)),
        10,
        10,
        10,
        0,
    );
    sim.combat.insert_actor(monster);
    sim.sessions.insert(
        ConnId(1),
        Session::new(
            ConnId(1),
            1,
            "user".to_string(),
            1,
            "Hero".to_string(),
            "town".to_string(),
            0,
        ),
    );

    let names = run_many(
        &mut sim,
        vec![
            Event::Combat(CombatEvent::AttackTargetRequested {
                conn: ConnId(1),
                sequence: 1,
                target: 2,
            }),
            Event::Combat(CombatEvent::UseGearSkillRequested {
                conn: ConnId(1),
                sequence: 2,
                slot: 1,
                dx: 0,
                dz: 0,
                target: Some(2),
            }),
        ],
    );
    assert_eq!(names[0], "combat.attack_target_requested");
    assert_eq!(names[1], "combat.use_gear_skill_requested");
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.target, Some(2), "message: {}", hero.message);
    let action = hero
        .action
        .as_ref()
        .expect("the skill started synchronously");
    assert_eq!(action.ability_key, "bonk_t1");
    assert_ne!(hero.message, "Target changed. Select again.");
    assert!(!sim.sessions[&ConnId(1)].rejected);
}

#[test]
fn duel_decline_is_visible_to_the_next_packet_in_the_same_batch() {
    let mut sim = duel_pair();
    run_many(
        &mut sim,
        vec![
            Event::Combat(CombatEvent::DuelRequested {
                conn: ConnId(1),
                sequence: 1,
                target: 2,
            }),
            Event::Combat(CombatEvent::DuelResponded {
                conn: ConnId(2),
                sequence: 2,
                target: 1,
                accept: false,
            }),
            Event::Combat(CombatEvent::DuelResponded {
                conn: ConnId(2),
                sequence: 3,
                target: 1,
                accept: true,
            }),
            Event::Combat(CombatEvent::DuelRequested {
                conn: ConnId(1),
                sequence: 4,
                target: 2,
            }),
        ],
    );
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.opponent, Some(2));
    assert_eq!(hero.message, "Duel invitation sent");
    let target = sim.combat.actor(2).unwrap();
    assert_eq!(target.opponent, Some(1));
    assert!(target.invited);
    assert!(target.duel_start.is_none());
}

#[test]
fn manual_move_cancels_windup_but_preserves_committed_attack() {
    let mut sim = sim();
    assert_eq!(
        sim.world.spawn(1, "town"),
        crate::game::services::world::WorldResult::Spawned
    );
    let spawn = sim.world.snapshot(1).unwrap().position;
    let mut hero =
        Combatant::new_hero(1, "Hero".to_string(), Some(Point::new(spawn.x, spawn.y, 0)));
    hero.region = Some("town".to_string());
    sim.combat.insert_actor(hero);
    let action = ActionState::new(
        1,
        1,
        ActionSource::Equipment { slot: 1 },
        1,
        "bonk_t1".to_string(),
        1,
        Some(2),
        0,
        sim.tick,
        sim.tick + 50,
        sim.tick + 100,
        sim.tick + 100,
    );
    sim.combat.actor_mut(1).unwrap().action = Some(action);
    let destination = crate::game::models::position::WorldPosition::new(spawn.x + 5000, spawn.y);

    let tick = sim.tick as i64;
    let events =
        crate::events::handlers::movement::manual_move(&mut sim, 1, destination, tick).unwrap();

    assert!(sim.combat.actor(1).unwrap().action.is_none());
    assert!(
        events
            .iter()
            .any(|event| event.name() == "movement.move_started")
    );
    assert!(
        !events
            .iter()
            .any(|event| event.name() == "combat.action_cancelled")
    );

    // Once committed, a dodge starts immediately without refunding the cast.
    let mut committed = ActionState::new(
        2,
        1,
        ActionSource::AutoAttack,
        0,
        "guard_cut_t1".to_string(),
        1,
        Some(2),
        0,
        sim.tick,
        sim.tick,
        sim.tick + 35,
        sim.tick + 35,
    );
    committed.committed = true;
    let hero = sim.combat.actor_mut(1).unwrap();
    hero.action = Some(committed);
    hero.next_attack = 150;
    let closer = crate::game::models::position::WorldPosition::new(spawn.x + 2000, spawn.y);
    crate::events::handlers::movement::manual_move(&mut sim, 1, closer, tick).unwrap();
    assert!(sim.world.snapshot(1).unwrap().moving);
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.action.as_ref().unwrap().id, 2);
    assert_eq!(hero.next_attack, 150);
}

#[test]
fn action_start_removes_stealth_before_returning() {
    let mut sim = duel();
    sim.combat
        .actor_mut(1)
        .unwrap()
        .abilities
        .insert(0, "auto_attack_longsword_t1".to_string());
    apply_effect(&mut sim, 1, 1, "stealth", 1, 1);

    actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 0 },
        0,
        "auto_attack_longsword_t1",
        Some(2),
    )
    .unwrap();

    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("stealth")
            .is_none()
    );
}

#[test]
fn gear_use_after_gathering_cancel_keeps_a_zero_victim_and_cancels_on_resolve() {
    let mut sim = duel();
    sim.sessions.insert(
        ConnId(1),
        Session::new(
            ConnId(1),
            1,
            "user".to_string(),
            1,
            "Hero".to_string(),
            "town".to_string(),
            0,
        ),
    );
    {
        let actor = sim.combat.actor_mut(1).unwrap();
        actor.abilities.insert(1, "bonk_t1".to_string());
        actor.gathering = Some(1);
    }

    let events = super::use_gear_skill::handle(&mut sim, ConnId(1), 1, 1, 0, 0, None).unwrap();
    let actor = sim.combat.actor(1).unwrap();
    assert!(actor.target.is_none());
    assert_eq!(actor.action.as_ref().unwrap().target, None);
    assert!(!sim.sessions[&ConnId(1)].rejected);
    assert!(
        !events
            .iter()
            .any(|event| event.name() == "combat.action_started"),
        "the packet command completes its immediate action phases"
    );

    let action = sim.combat.actor(1).unwrap().action.clone().unwrap();
    sim.tick = action.resolve_tick;
    let names = run(
        &mut sim,
        Event::Combat(CombatEvent::ActionResolved {
            actor: 1,
            action_id: action.id,
        }),
    );
    assert!(sim.combat.actor(1).unwrap().action.is_none());
    assert!(names.iter().any(|name| *name == "combat.action_cancelled"));
}

#[test]
fn target_switch_during_a_cast_keeps_the_original_target() {
    let mut sim = duel();
    spawn_monster(&mut sim, 3, "bee", Point::new(3000, 0, 0));
    sim.tick = 3;
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.abilities.insert(1, "life_fracture_t1".to_string());
        hero.item_uids.insert(1, 99);
    }
    let events = actions::start(
        &mut sim,
        1,
        ActionSource::Equipment { slot: 1 },
        1,
        "life_fracture_t1",
        Some(2),
    )
    .unwrap();
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    for event in events {
        engine.enqueue(event);
    }
    drain(&mut sim, &mut engine, 3);
    assert!(
        !sim.combat
            .actor(1)
            .unwrap()
            .action
            .as_ref()
            .unwrap()
            .committed
    );

    super::target_requested::handle(&mut sim, None, 0, 1, 3, None).unwrap();
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.target, Some(3));
    assert_eq!(hero.action.as_ref().unwrap().target, Some(2));

    sim.tick = 55;
    drain(&mut sim, &mut engine, 55);
    sim.tick = 100;
    drain(&mut sim, &mut engine, 100);
    assert_eq!(sim.combat.actor(2).unwrap().max_hp(), 460);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 460);
    assert_eq!(sim.combat.actor(3).unwrap().hp, 32);
    assert_eq!(sim.combat.actor(1).unwrap().target, Some(3));
}

#[test]
fn target_request_keeps_stealth_until_the_attack_starts() {
    let mut sim = duel();
    sim.combat.actor_mut(1).unwrap().target = None;
    sim.combat.actor_mut(2).unwrap().point = Some(Point::new(0, 0, 0));
    apply_effect(&mut sim, 1, 1, "stealth", 1, 1);

    super::target_requested::handle(&mut sim, None, 0, 1, 2, None).unwrap();

    let actor = sim.combat.actor(1).unwrap();
    assert_eq!(actor.target, Some(2));
    assert!(actor.effects.find_by_key("stealth").is_some());
}

fn town_hero(sim: &mut Sim, id: i64) -> Point {
    assert!(matches!(sim.world.spawn(id, "town"), WorldResult::Spawned));
    let point = sim.world.snapshot(id).unwrap().position;
    let mut actor = Combatant::new_hero(id, "Hero", Some(point));
    actor.region = Some("town".to_string());
    sim.combat.insert_actor(actor);
    point
}

fn town_direction_with_room(sim: &Sim, from: Point, tiles: i32) -> (i32, i32) {
    let map = sim.world.map("town").unwrap();
    for direction in [
        (1, 0),
        (-1, 0),
        (0, 1),
        (0, -1),
        (1, 1),
        (1, -1),
        (-1, 1),
        (-1, -1),
    ] {
        let path = step::step_points(map, from, direction, tiles, |_| false);
        if path.len() == tiles as usize {
            return direction;
        }
    }
    panic!("town has no clear {tiles}-tile direction from {from:?}");
}

fn town_tile_ahead(from: Point, direction: (i32, i32), tiles: i32) -> (i32, i32) {
    let tile = from.horizontal().tile_position();
    (tile.x + direction.0 * tiles, tile.y + direction.1 * tiles)
}

fn town_point_in_tile(sim: &Sim, from: Point, direction: (i32, i32), tiles: i32) -> Point {
    let map = sim.world.map("town").unwrap();
    let path = step::step_points(map, from, direction, tiles, |_| false);
    let tile = town_tile_ahead(from, direction, tiles);
    *path
        .iter()
        .find(|point| step::tile_key(**point) == tile)
        .expect("tile on the clear path")
}

fn town_monster_target(sim: &mut Sim, id: i64, point: Point) {
    let mut target =
        Combatant::new_monster(id, "dummy", "Dummy", 500, 0.4, Some(point), 10, 10, 10, 0);
    target.region = Some("town".to_string());
    sim.combat.insert_actor(target);
}

fn drain_at(sim: &mut Sim, engine: &mut Engine, names: &mut Vec<&'static str>) {
    engine.drain(sim.tick, &mut |event| {
        names.push(event.name());
        dispatch(sim, event)
    });
}

#[test]
fn knockback_stops_before_an_occupied_tile() {
    let mut sim = sim();
    let home = home_point(&sim);
    let direction = town_direction_with_room(&sim, home, 3);
    let blocker_point = town_point_in_tile(&sim, home, direction, 2);
    spawn_monster(&mut sim, 51, "bee", blocker_point);
    sim.combat.actor_mut(51).unwrap().region = Some("town".to_string());
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterSpawn {
            actor: 50,
            species: "bee".to_string(),
            region: "town".to_string(),
            point: home,
            aggro: 0.0,
            leash: 100.0,
            wander: 0.0,
            arena_match: None,
        }),
    );
    let home_tile = home.horizontal().tile_position();
    let origin = Point::new(
        (home_tile.x - direction.0) * 1000 + 500,
        (home_tile.y - direction.1) * 1000 + 500,
        home.height,
    );
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::KnockbackRequested {
            actor: 50,
            origin,
            tiles: 3,
        }),
    );
    assert!(
        sim.combat
            .actor(50)
            .unwrap()
            .movement
            .as_ref()
            .unwrap()
            .is_moving()
    );
    let mut tick = sim.tick;
    for _ in 0..100 {
        tick += 1;
        sim.tick = tick;
        let _ = run(
            &mut sim,
            Event::Combat(CombatEvent::MonsterMoveDue { actor: 50 }),
        );
        if !sim
            .combat
            .actor(50)
            .unwrap()
            .movement
            .as_ref()
            .unwrap()
            .is_moving()
        {
            break;
        }
    }
    let end = sim
        .combat
        .actor(50)
        .unwrap()
        .movement
        .as_ref()
        .unwrap()
        .position();
    assert_eq!(step::tile_key(end), town_tile_ahead(home, direction, 1));
}

#[test]
fn blood_rush_charges_then_resolves_at_arrival() {
    let mut sim = sim();
    let start_point = town_hero(&mut sim, 1);
    let direction = town_direction_with_room(&sim, start_point, 3);
    let target_point = town_point_in_tile(&sim, start_point, direction, 3);
    town_monster_target(&mut sim, 2, target_point);
    sim.combat.actor_mut(1).unwrap().target = Some(2);
    start(&mut sim, "waraxe_blood_rush_t1", 1, 1, 0);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::ActionResolved {
        actor: 1,
        action_id: 1,
    }));
    let mut names = Vec::new();
    drain_at(&mut sim, &mut engine, &mut names);
    assert!(sim.world.snapshot(1).unwrap().moving);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);
    let mut tick = 0;
    for _ in 0..200 {
        tick += 1;
        sim.tick = tick;
        if sim.world.snapshot(1).unwrap().moving {
            sim.world.advance(1, tick as i64);
        }
        drain_at(&mut sim, &mut engine, &mut names);
        if sim.combat.actor(2).unwrap().hp < 500 {
            break;
        }
    }
    assert!(sim.combat.actor(2).unwrap().hp < 500);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("blood_rush")
            .is_some()
    );
    assert_eq!(
        step::tile_key(sim.world.snapshot(1).unwrap().position),
        town_tile_ahead(start_point, direction, 2)
    );
    assert!(only_swings(&sim, 1));
    assert!(
        names
            .iter()
            .any(|name| name.contains("waraxe_blood_rush_t1"))
    );
}

#[test]
fn blood_rush_consumes_weapon_skill_at_arrival() {
    let mut sim = sim();
    let start_point = town_hero(&mut sim, 1);
    let direction = town_direction_with_room(&sim, start_point, 3);
    let target_point = town_point_in_tile(&sim, start_point, direction, 3);
    town_monster_target(&mut sim, 2, target_point);
    sim.combat.actor_mut(1).unwrap().target = Some(2);
    apply_effect(&mut sim, 1, 1, "execution_window", 1, 1);
    start(&mut sim, "waraxe_blood_rush_t1", 1, 1, 0);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::ActionResolved {
        actor: 1,
        action_id: 1,
    }));
    let mut names = Vec::new();
    drain_at(&mut sim, &mut engine, &mut names);
    assert!(sim.world.snapshot(1).unwrap().moving);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("execution_window")
            .is_some()
    );
    let mut tick = 0;
    for _ in 0..200 {
        tick += 1;
        sim.tick = tick;
        if sim.world.snapshot(1).unwrap().moving {
            sim.world.advance(1, tick as i64);
        }
        drain_at(&mut sim, &mut engine, &mut names);
        if sim
            .combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("execution_window")
            .is_none()
        {
            break;
        }
    }
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("execution_window")
            .is_none()
    );
    assert!(sim.combat.actor(2).unwrap().hp < 500);
    assert!(only_swings(&sim, 1));
}

#[test]
fn blood_rush_keeps_target_disrupt_before_arrival() {
    let mut sim = sim();
    let start_point = town_hero(&mut sim, 1);
    let direction = town_direction_with_room(&sim, start_point, 3);
    let target_point = town_point_in_tile(&sim, start_point, direction, 3);
    town_monster_target(&mut sim, 2, target_point);
    sim.combat.actor_mut(1).unwrap().target = Some(2);
    apply_effect(&mut sim, 1, 2, "disrupt", 1, 3);
    start(&mut sim, "waraxe_blood_rush_t1", 1, 1, 0);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::ActionResolved {
        actor: 1,
        action_id: 1,
    }));
    let mut names = Vec::new();
    drain_at(&mut sim, &mut engine, &mut names);
    assert!(sim.world.snapshot(1).unwrap().moving);
    assert_eq!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("disrupt")
            .unwrap()
            .stacks,
        3
    );
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);
    let mut tick = 0;
    for _ in 0..200 {
        tick += 1;
        sim.tick = tick;
        if sim.world.snapshot(1).unwrap().moving {
            sim.world.advance(1, tick as i64);
        }
        drain_at(&mut sim, &mut engine, &mut names);
        if sim.combat.actor(1).unwrap().action.is_none() {
            break;
        }
    }
    assert_eq!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("disrupt")
            .unwrap()
            .stacks,
        3
    );
    assert!(sim.combat.actor(2).unwrap().hp < 500);
}

#[test]
fn blood_rush_consumes_action_start_before_arrival() {
    let mut sim = sim();
    let start_point = town_hero(&mut sim, 1);
    let direction = town_direction_with_room(&sim, start_point, 3);
    let target_point = town_point_in_tile(&sim, start_point, direction, 3);
    town_monster_target(&mut sim, 2, target_point);
    sim.combat.actor_mut(1).unwrap().target = Some(2);
    start(&mut sim, "waraxe_blood_rush_t1", 1, 1, 0);
    apply_effect(&mut sim, 1, 1, "stealth", 1, 1);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::ActionResolved {
        actor: 1,
        action_id: 1,
    }));
    let mut names = Vec::new();
    drain_at(&mut sim, &mut engine, &mut names);
    assert!(sim.world.snapshot(1).unwrap().moving);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("stealth")
            .is_none()
    );
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);
}

#[test]
fn kite_guarded_advance_waits_for_arrival_before_guarding() {
    let mut sim = sim();
    let start_point = town_hero(&mut sim, 1);
    let direction = town_direction_with_room(&sim, start_point, 3);
    let target_point = town_point_in_tile(&sim, start_point, direction, 3);
    town_monster_target(&mut sim, 2, target_point);
    sim.combat.actor_mut(1).unwrap().target = Some(2);
    start(&mut sim, "kite_guarded_advance_t1", 1, 1, 0);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::ActionResolved {
        actor: 1,
        action_id: 1,
    }));
    let mut names = Vec::new();
    drain_at(&mut sim, &mut engine, &mut names);
    assert!(sim.world.snapshot(1).unwrap().moving);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("kite_guard")
            .is_none()
    );
    let mut tick = 0;
    for _ in 0..200 {
        tick += 1;
        sim.tick = tick;
        if sim.world.snapshot(1).unwrap().moving {
            sim.world.advance(1, tick as i64);
        }
        drain_at(&mut sim, &mut engine, &mut names);
        if sim
            .combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("kite_guard")
            .is_some()
        {
            break;
        }
    }
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("kite_guard")
            .is_some()
    );
    let end = sim.world.snapshot(1).unwrap().position;
    assert_eq!(
        step::tile_key(end),
        town_tile_ahead(start_point, direction, 2)
    );
    assert_ne!(step::tile_key(end), step::tile_key(target_point));
    assert!(only_swings(&sim, 1));
}

#[test]
fn kite_without_direction_guards_in_place() {
    let mut sim = sim();
    let start_point = town_hero(&mut sim, 1);
    town_monster_target(&mut sim, 2, start_point);
    sim.combat.actor_mut(1).unwrap().target = Some(2);
    start(&mut sim, "kite_guarded_advance_t1", 1, 1, 0);
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::ActionResolved {
        actor: 1,
        action_id: 1,
    }));
    let mut names = Vec::new();
    drain_at(&mut sim, &mut engine, &mut names);
    assert!(!sim.world.snapshot(1).unwrap().moving);
    assert_eq!(sim.world.snapshot(1).unwrap().position, start_point);
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("kite_guard")
            .is_some()
    );
    assert!(only_swings(&sim, 1));
}

#[test]
fn knockback_pushes_a_monster_and_keeps_nature_root() {
    let mut sim = sim();
    let home = home_point(&sim);
    let target = point_between(&mut sim, home, 4.0, 8.0);
    let route = sim.world.monster_route("town", home, target).unwrap();
    assert!(route.len() > 1);
    let next = route[1];
    let origin = Point::new(home.x * 2 - next.x, home.y * 2 - next.y, home.height);
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterSpawn {
            actor: 50,
            species: "bee".to_string(),
            region: "town".to_string(),
            point: home,
            aggro: 0.0,
            leash: 100.0,
            wander: 0.0,
            arena_match: None,
        }),
    );
    apply_effect(&mut sim, 1, 50, "nature_root", 1, 1);
    assert!(sim.combat.actor(50).unwrap().count("nature_root") > 0);

    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::KnockbackRequested {
            actor: 50,
            origin,
            tiles: 3,
        }),
    );
    let monster = sim.combat.actor(50).unwrap();
    assert!(monster.count("nature_root") > 0);
    assert!(monster.movement.as_ref().unwrap().is_moving());
    assert_eq!(
        monster.movement.as_ref().unwrap().owner(),
        MovementOwner::Forced
    );
    assert_eq!(decision_due(&sim, 50), Some(sim.tick + 30));

    let before = monster.point;
    sim.tick += 1;
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterMoveDue { actor: 50 }),
    );
    assert_ne!(sim.combat.actor(50).unwrap().point, before);
    assert_eq!(
        sim.combat
            .actor(50)
            .unwrap()
            .movement
            .as_ref()
            .unwrap()
            .owner(),
        MovementOwner::Forced
    );
}

#[test]
fn knockback_pushes_an_immune_target_and_does_not_skip_the_black_dragon() {
    let mut sim = sim();
    let home = home_point(&sim);
    let target = point_between(&mut sim, home, 4.0, 8.0);
    let route = sim.world.monster_route("town", home, target).unwrap();
    let next = route[1];
    let origin = Point::new(home.x * 2 - next.x, home.y * 2 - next.y, home.height);
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::MonsterSpawn {
            actor: 50,
            species: "bee".to_string(),
            region: "town".to_string(),
            point: home,
            aggro: 0.0,
            leash: 100.0,
            wander: 0.0,
            arena_match: None,
        }),
    );
    apply_effect(&mut sim, 1, 50, "displacement_immune", 1, 1);
    let _ = run(
        &mut sim,
        Event::Combat(CombatEvent::KnockbackRequested {
            actor: 50,
            origin,
            tiles: 3,
        }),
    );
    assert_eq!(
        sim.combat
            .actor(50)
            .unwrap()
            .movement
            .as_ref()
            .unwrap()
            .owner(),
        MovementOwner::Forced
    );

    let mut raid = raid_sim();
    let map = raid.world.map("dragon_lair").unwrap();
    let point = map.point(map.nearest(map.spawn(), 750, 500));
    let _ = run(
        &mut raid,
        Event::Combat(CombatEvent::MonsterSpawn {
            actor: 60,
            species: "black_dragon".to_string(),
            region: "dragon_lair".to_string(),
            point,
            aggro: 0.0,
            leash: 100.0,
            wander: 0.0,
            arena_match: None,
        }),
    );
    let origin = Point::new(point.x - 1000, point.y, point.height);
    let _ = run(
        &mut raid,
        Event::Combat(CombatEvent::KnockbackRequested {
            actor: 60,
            origin,
            tiles: 3,
        }),
    );
    assert_eq!(
        raid.combat
            .actor(60)
            .unwrap()
            .movement
            .as_ref()
            .unwrap()
            .owner(),
        MovementOwner::Forced
    );
}

#[test]
fn monster_on_hit_stacks_cap_at_seven() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bilewraith", Point::new(1000, 0, 0));
    for _ in 0..3 {
        let mut spec = DamageSpec::fixed(5);
        spec.origin = DamageOrigin::Ability {
            action_id: 1,
            key: "bilewraith_t2".to_string(),
            hit: 1,
        };
        spec.lifesteal = false;
        run(
            &mut sim,
            Event::Combat(CombatEvent::DamageRequested {
                source: 2,
                target: 1,
                spec,
            }),
        );
    }
    let poison = sim
        .combat
        .actor(1)
        .unwrap()
        .effects
        .find_by_key("poison_stack")
        .unwrap();
    assert_eq!(poison.stacks, 7);
}

#[test]
fn monster_bonus_and_followup_hits_skip_on_hit_effects() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bilewraith", Point::new(1000, 0, 0));
    for tag in ["bonus", "followup"] {
        let mut spec = DamageSpec::fixed(5);
        spec.origin = DamageOrigin::Ability {
            action_id: 1,
            key: "bilewraith_t2".to_string(),
            hit: 1,
        };
        spec.lifesteal = false;
        spec.tags.push(tag.to_string());
        run(
            &mut sim,
            Event::Combat(CombatEvent::DamageRequested {
                source: 2,
                target: 1,
                spec,
            }),
        );
    }
    assert!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("poison_stack")
            .is_none()
    );
}

#[test]
fn innate_monster_power_ignores_disrupt_and_does_not_consume_it() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0))));
    spawn_monster(&mut sim, 2, "bilewraith", Point::new(1000, 0, 0));
    apply_effect(&mut sim, 1, 2, "disrupt", 1, 3);
    let (action, mut engine) = start_monster_action(&mut sim, 2, 0, "bilewraith_t2");
    sim.tick = action.resolve_tick;
    engine.drain(sim.tick, &mut |event| dispatch(&mut sim, event));
    assert_eq!(sim.combat.actor(1).unwrap().hp, 500 - 18 * 100 / 110);
    assert_eq!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("disrupt")
            .unwrap()
            .stacks,
        3
    );
}

#[test]
fn area_targets_resolve_with_their_after_hit_before_the_next_target() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "First", Some(Point::new(0, 0, 0))));
    sim.combat.insert_actor(Combatant::new_hero(
        3,
        "Second",
        Some(Point::new(2000, 0, 0)),
    ));
    spawn_monster(&mut sim, 2, "vesperion", Point::new(1000, 0, 0));
    apply_effect(&mut sim, 1, 2, "disrupt", 1, 3);
    apply_effect(&mut sim, 2, 1, "poison_stack", 1, 3);
    apply_effect(&mut sim, 2, 3, "poison_stack", 1, 3);
    let (action, mut engine) = start_monster_action(&mut sim, 2, 1, "flurry_t1");
    sim.tick = action.resolve_tick;
    let mut order = Vec::new();
    engine.drain(sim.tick, &mut |event| {
        match &event {
            Event::Combat(CombatEvent::MonsterIncomingTarget { target, .. }) => {
                order.push(format!("incoming:{target}"));
            }
            Event::Combat(CombatEvent::DamageRequested { target, spec, .. }) => {
                let kind = if spec.tags.iter().any(|tag| tag == "followup") {
                    "followup"
                } else {
                    "main"
                };
                order.push(format!("damage:{target}:{kind}"));
            }
            Event::Ability(AbilityEvent::FlurryT1(action))
                if matches!(action.phase, Some(AbilityPhase::AfterHit(_))) =>
            {
                if let Some(AbilityPhase::AfterHit(report)) = &action.phase {
                    order.push(format!("after:{}", report.target));
                }
            }
            _ => {}
        }
        dispatch(&mut sim, event)
    });
    let after_first = order.iter().position(|value| value == "after:1").unwrap();
    let incoming_second = order
        .iter()
        .position(|value| value == "incoming:3")
        .unwrap();
    assert!(after_first < incoming_second, "{order:?}");
    assert_eq!(
        order
            .iter()
            .filter(|value| *value == "damage:1:followup")
            .count(),
        3
    );
    assert_eq!(
        order
            .iter()
            .filter(|value| *value == "damage:3:followup")
            .count(),
        3
    );
    assert_eq!(
        sim.combat
            .actor(2)
            .unwrap()
            .effects
            .find_by_key("disrupt")
            .unwrap()
            .stacks,
        3
    );
    for hero in [1, 3] {
        assert!(
            sim.combat
                .actor(hero)
                .unwrap()
                .effects
                .find_by_key("poison_stack")
                .is_none()
        );
    }
}

#[test]
fn collector_nova_divides_power_by_the_affected_heroes_and_skips_the_heal() {
    let mut sim = sim();
    sim.combat
        .insert_actor(Combatant::new_hero(1, "First", Some(Point::new(0, 0, 0))));
    sim.combat.insert_actor(Combatant::new_hero(
        3,
        "Second",
        Some(Point::new(2000, 0, 0)),
    ));
    spawn_monster(&mut sim, 2, "veyl", Point::new(1000, 0, 0));
    sim.combat.actor_mut(2).unwrap().hp = 1000;
    let _ = start_monster_action(&mut sim, 2, 0, "veyl_t6");
    {
        let actor = sim.combat.actor_mut(2).unwrap();
        actor.action = None;
        actor.next_attack = 0;
    }
    let (action, mut engine) = start_monster_action(&mut sim, 2, 0, "veyl_t6");
    assert!(sim.combat.actor(2).unwrap().nova_active());
    sim.tick = action.resolve_tick;
    engine.drain(sim.tick, &mut |event| dispatch(&mut sim, event));
    let damage = 112 * 100 / 110;
    assert_eq!(sim.combat.actor(1).unwrap().hp, 500 - damage);
    assert_eq!(sim.combat.actor(3).unwrap().hp, 500 - damage);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 1000);
}

#[test]
fn gbow_confident_shot_consumes_the_attackers_trained_shot() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "trained_shot", 1, 2);
    start(&mut sim, "gbow_confident_shot_t1", 1, 1, 0);
    resolve(&mut sim);
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.effects.find_by_key("trained_shot").is_none());
    assert_eq!(
        hero.effects.find_by_key("confident_shot").unwrap().stacks,
        2
    );
}

#[test]
fn tunic_vanish_keeps_the_selection() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "disrupt", 1, 3);
    start(&mut sim, "tunic_vanish_t1", 1, 1, 0);
    if let Some(action) = sim.combat.actor_mut(1).unwrap().action.as_mut() {
        action.target = Some(1);
    }
    resolve(&mut sim);
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.target, Some(2));
    assert!(hero.action.is_none());
    assert!(hero.effects.find_by_key("stealth").is_some());
    assert_eq!(hero.effects.find_by_key("disrupt").unwrap().stacks, 3);
}

#[test]
fn self_cast_consumes_disrupt_when_the_cast_completes() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "disrupt", 1, 3);
    start(&mut sim, "robe_time_skip_t1", 1, 1, 0);
    if let Some(action) = sim.combat.actor_mut(1).unwrap().action.as_mut() {
        action.target = None;
    }
    run(
        &mut sim,
        Event::Combat(CombatEvent::ActionCommitted {
            actor: 1,
            action_id: 1,
        }),
    );
    let hero = sim.combat.actor(1).unwrap();
    assert_eq!(hero.effects.find_by_key("disrupt").unwrap().stacks, 2);
}

#[test]
fn shatter_reduces_a_shield_before_damage_and_skips_after_hit() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "guarded_shield", 1, 20);
    hit(&mut sim, 2, 1, 10);
    assert_eq!(
        sim.combat
            .actor(1)
            .unwrap()
            .effects
            .find_by_key("guarded_shield")
            .unwrap()
            .stacks,
        45
    );

    apply_effect(&mut sim, 1, 2, "guarded_shield", 1, 20);
    start(&mut sim, "shatter_t1", 1, 1, 0);
    resolve(&mut sim);
    let target = sim.combat.actor(2).unwrap();
    assert!(target.effects.find_by_key("guarded_shield").is_none());
    assert!(target.effects.find_by_key("shattered_defense").is_none());
}

#[test]
fn monster_obstruction_checks_the_next_step_in_the_same_region() {
    let mut sim = sim();
    spawn_monster(&mut sim, 50, "bee", Point::new(0, 0, 0));
    spawn_monster(&mut sim, 60, "bee", Point::new(3000, 0, 0));
    for (id, point) in [(50, Point::new(0, 0, 0)), (60, Point::new(3000, 0, 0))] {
        let monster = sim.combat.actor_mut(id).unwrap();
        monster.region = Some("town".to_string());
        monster.movement = Some(MovementState::new(point, 2).unwrap());
    }
    let current = Point::new(0, 0, 0);
    let other = Point::new(3000, 0, 0);
    sim.combat.ensure_monster_cells();
    assert!(super::monster_move_due::blocked_in(
        &sim.combat,
        50,
        current,
        other
    ));
    assert!(!super::monster_move_due::blocked_in(
        &sim.combat,
        50,
        Point::new(1000, 0, 0),
        Point::new(2000, 0, 0)
    ));
    sim.combat.actor_mut(60).unwrap().region = Some("wetlands".to_string());
    sim.combat.sync_monster_cell(60);
    assert!(!super::monster_move_due::blocked_in(
        &sim.combat,
        50,
        current,
        other
    ));
}

#[test]
fn monster_detour_respects_the_blocked_predicate() {
    let mut sim = sim();
    let home = home_point(&sim);
    let target = point_between(&mut sim, home, 4.0, 8.0);
    assert!(
        sim.world
            .monster_detour_route("town", home, target, Some(home), 100.0, None, &|_| false)
            .is_some()
    );
    assert!(
        sim.world
            .monster_detour_route("town", home, target, Some(home), 100.0, None, &|_| true)
            .is_none()
    );
}

#[test]
fn longsword_third_swing_consumes_measured_swing_without_readding() {
    let mut sim = duel();
    apply_effect(&mut sim, 1, 1, "measured_swing", 1, 2);
    start(&mut sim, "auto_attack_longsword_t1", 1, 0, 0);
    resolve(&mut sim);
    let hero = sim.combat.actor(1).unwrap();
    assert!(hero.effects.find_by_key("measured_swing").is_none());
    assert!(hero.effects.find_by_key("execution_window").is_some());
    assert_eq!(sim.combat.actor(2).unwrap().hp, 475);
}

#[test]
fn slot_one_attack_key_uses_generic_skill_damage() {
    let mut sim = duel();
    apply_effect(&mut sim, 2, 2, "timed_block", 1, 1);
    start(&mut sim, "kindle_t1", 1, 1, 0);
    resolve(&mut sim);
    let target = sim.combat.actor(2).unwrap();
    assert!(target.effects.find_by_key("burn").is_none());
    assert!(target.effects.find_by_key("timed_block").is_none());
    assert!(target.effects.find_by_key("counter_strike").is_none());
    assert_eq!(target.hp, 482);
}

fn decision_due(sim: &Sim, actor: i64) -> Option<u64> {
    sim.combat.actor(actor).and_then(|monster| {
        monster.memory.iter().find_map(|memory| match memory {
            MonsterMemory::Timer { key, due_tick } if key == "decision" => Some(*due_tick),
            _ => None,
        })
    })
}

/// Give the town one safe zone: a square around `center`.
fn town_safe_zone(sim: &mut Sim, directory: &Path, center: Point, half: f64) {
    let (x, z) = (f64::from(center.x) / 1000.0, f64::from(center.y) / 1000.0);
    let corners = [
        [x - half, z - half],
        [x + half, z - half],
        [x + half, z + half],
        [x - half, z + half],
    ];
    std::fs::write(
        directory.join("town-safe.json"),
        serde_json::json!({ "areas": [{ "id": 1, "vertices": corners }] }).to_string(),
    )
    .unwrap();
    sim.world.enable_safe_zones("town", directory).unwrap();
}

/// Two heroes in town, the first in a safe zone, and a monster beside them.
fn town_with_safe_hero(directory: &Path) -> Sim {
    let mut sim = sim();
    let home = home_point(&sim);
    let direction = town_direction_with_room(&sim, home, 6);
    let outside = town_point_in_tile(&sim, home, direction, 6);
    town_safe_zone(&mut sim, directory, home, 2.0);
    for (id, name, point) in [(1, "Inside", home), (2, "Outside", outside)] {
        let mut hero = Combatant::new_hero(id, name, Some(point));
        hero.region = Some("town".to_string());
        hero.hp = 500;
        hero.original_max_hp = 500;
        sim.combat.insert_actor(hero);
        assert_eq!(sim.world.spawn(id, "town"), WorldResult::Spawned);
        sim.world.place_for_test(id, point);
    }
    town_monster_target(&mut sim, 50, outside);
    run(&mut sim, Event::Tick(TickEvent::Tick { tick: 1 }));
    sim
}

#[test]
fn safe_zones_stop_players_and_monsters() {
    let directory = tempfile::tempdir().unwrap();
    let mut sim = town_with_safe_hero(directory.path());
    assert!(sim.combat.actor(1).unwrap().safe);
    assert!(!sim.combat.actor(2).unwrap().safe);
    for (source, target) in [(1, 2), (2, 1), (1, 50), (50, 1)] {
        assert!(!sim.combat.hostile(source, target), "{source} to {target}");
        let before = sim.combat.actor(target).unwrap().hp;
        run(&mut sim, direct_damage(source, target, 20));
        run(&mut sim, damage_without_direct(source, target, 20));
        assert_eq!(sim.combat.actor(target).unwrap().hp, before);
    }

    // The same people may fight once the hero walks out.
    let outside = sim.world.snapshot(2).unwrap().position;
    sim.world.place_for_test(1, outside);
    run(&mut sim, Event::Tick(TickEvent::Tick { tick: 2 }));
    assert!(!sim.combat.actor(1).unwrap().safe);
    for (source, target) in [(1, 2), (2, 1), (1, 50), (50, 1)] {
        assert!(sim.combat.hostile(source, target), "{source} to {target}");
    }
    run(&mut sim, direct_damage(2, 1, 20));
    assert!(sim.combat.actor(1).unwrap().hp < 500);

    // Party members stay friendly on open ground.
    for id in [1, 2] {
        sim.combat.actor_mut(id).unwrap().party = Some(7);
    }
    assert!(!sim.combat.hostile(1, 2));
}

#[test]
fn a_duel_still_works_inside_a_safe_zone() {
    let directory = tempfile::tempdir().unwrap();
    let mut sim = town_with_safe_hero(directory.path());
    let point = sim.world.snapshot(1).unwrap().position;
    for (id, other) in [(1, 2), (2, 1)] {
        let hero = sim.combat.actor_mut(id).unwrap();
        hero.safe = true;
        hero.opponent = Some(other);
        hero.duel_start = Some(point);
    }
    assert!(sim.combat.hostile(1, 2));
    run(&mut sim, direct_damage(1, 2, 20));
    assert!(sim.combat.actor(2).unwrap().hp < 500);
}

#[test]
fn monsters_walk_around_safe_zones_and_out_of_them() {
    let directory = tempfile::tempdir().unwrap();
    let mut sim = sim();
    let home = home_point(&sim);
    // Find a straight walk through the middle of a small zone.
    let map = sim.world.map("town").unwrap();
    let (from, middle, to) = map
        .walkable_surfaces()
        .into_iter()
        .filter(|point| home.horizontal().distance_squared(point.horizontal()) < 40_000_i64.pow(2))
        .find_map(|middle| {
            let clear = |dx, dy| {
                let path = step::step_points(map, middle, (dx, dy), 6, |_| false);
                (path.len() == 6).then(|| path[5])
            };
            let (west, east) = (clear(-1, 0)?, clear(1, 0)?);
            let sides = clear(0, 1).is_some() && clear(0, -1).is_some();
            sides.then_some((west, middle, east))
        })
        .expect("open ground in town");
    town_safe_zone(&mut sim, directory.path(), middle, 1.5);
    let path = sim.world.monster_route("town", from, to).unwrap();
    assert!(
        path.iter()
            .all(|point| !sim.world.in_safe_zone("town", *point))
    );
    assert!(sim.world.monster_route("town", from, middle).is_none());
    assert!(sim.world.monster_route("town", middle, to).is_some());
}

#[test]
fn safe_zones_and_monster_spawns_never_overlap() {
    use crate::game::models::safe_zone::SafeZone;
    use crate::game::services::population::{MonsterLayoutDraft, MonsterPopulation};

    let directory = tempfile::tempdir().unwrap();
    let mut sim = sim();
    let edits = directory.path().join("edits");
    std::fs::create_dir_all(&edits).unwrap();
    let catalog = sim.catalogs.monsters.clone();
    sim.monsters = MonsterPopulation::with_editor(&sim.world, &catalog, &edits).unwrap();
    let map = sim.world.map("town").unwrap();
    let site = map
        .walkable_surfaces()
        .into_iter()
        .find(|point| {
            sim.monsters.permits_spawn("town", map, *point)
                && map.unique_surface(point.horizontal()) >= 0
        })
        .unwrap();
    let (x, z) = (f64::from(site.x) / 1000.0, f64::from(site.y) / 1000.0);
    let draft = |sim: &Sim| -> MonsterLayoutDraft {
        let mut value = sim.monsters.editor_layout("town").unwrap();
        value["sites"] = serde_json::json!({ "bee": [[x, z]] });
        value["settings"]["bee"]["count"] = serde_json::json!(1);
        serde_json::from_value(value).unwrap()
    };

    // A zone may not cover a saved spawn point.
    let first = draft(&sim);
    sim.monsters.save_layout(&sim.world, "town", first).unwrap();
    let square = |half: f64| SafeZone {
        id: 1,
        vertices: vec![
            [x - half, z - half],
            [x + half, z - half],
            [x + half, z + half],
            [x - half, z + half],
        ],
    };
    let message = sim.monsters.safe_conflict("town", &[square(3.0)]);
    assert!(message.unwrap().contains("covers a bee spawn point"));

    // A layout may not put a spawn point into a saved zone.
    town_safe_zone(&mut sim, directory.path(), site, 3.0);
    let second = draft(&sim);
    assert!(
        sim.monsters
            .save_layout(&sim.world, "town", second)
            .is_err()
    );

    // Areas collide when they cross, or when one holds the other.
    let zone = square(3.0);
    assert!(zone.overlaps(&square(1.0).vertices));
    assert!(square(1.0).overlaps(&zone.vertices));
    let shifted: Vec<[f64; 2]> = zone.vertices.iter().map(|[x, z]| [x + 4.0, *z]).collect();
    assert!(zone.overlaps(&shifted));
    let far: Vec<[f64; 2]> = zone.vertices.iter().map(|[x, z]| [x + 7.0, *z]).collect();
    assert!(!zone.overlaps(&far));
}

#[test]
fn outsiders_can_kill_a_duelist_only_on_open_ground() {
    let directory = tempfile::tempdir().unwrap();
    let mut sim = town_with_safe_hero(directory.path());
    let outside = sim.world.snapshot(2).unwrap().position;
    let mut third = Combatant::new_hero(3, "Outsider", Some(outside));
    third.region = Some("town".to_string());
    third.hp = 500;
    third.original_max_hp = 500;
    sim.combat.insert_actor(third);
    for (id, other) in [(1, 2), (2, 1)] {
        let hero = sim.combat.actor_mut(id).unwrap();
        hero.opponent = Some(other);
        hero.duel_start = Some(outside);
        hero.duel_ready = sim.tick + 300;
    }
    // Hero 1 stands in the safe zone, hero 2 does not.
    assert!(!sim.combat.hostile(3, 1));
    run(&mut sim, direct_damage(3, 1, 20));
    assert_eq!(sim.combat.actor(1).unwrap().hp, 500);
    assert!(sim.combat.hostile(3, 2) && sim.combat.hostile(2, 3));

    // The countdown holds back the opponent, not the outsider.
    run(&mut sim, direct_damage(1, 2, 20));
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);
    let names = run(&mut sim, direct_damage(3, 2, 5_000));
    assert!(names.contains(&"inventory.death_penalty"), "{names:?}");
    assert!(sim.combat.actor(2).unwrap().dead);
    assert!(sim.combat.actor(1).unwrap().duel_start.is_none());
    assert_eq!(sim.combat.actor(1).unwrap().opponent, None);
}

fn accept_duel(sim: &mut Sim) {
    run(
        sim,
        Event::Combat(CombatEvent::DuelRequested {
            conn: ConnId(1),
            sequence: 1,
            target: 2,
        }),
    );
    run(
        sim,
        Event::Combat(CombatEvent::DuelResponded {
            conn: ConnId(2),
            sequence: 2,
            target: 1,
            accept: true,
        }),
    );
}

fn duel_turn(sim: &mut Sim, tick: u64, order: [i64; 2]) {
    sim.tick = tick;
    for actor in order {
        run(sim, Event::Combat(CombatEvent::HeroUpdateDue { actor }));
    }
}

#[test]
fn a_duel_gives_back_the_health_from_before_it_started() {
    let mut sim = duel_pair();
    sim.combat.actor_mut(1).unwrap().hp = 320;
    sim.combat.actor_mut(2).unwrap().hp = 150;
    accept_duel(&mut sim);
    sim.tick = 300;
    for id in [1, 2] {
        let actor = sim.combat.actor_mut(id).unwrap();
        actor.gcd_until = 900;
        actor.next_attack = 950;
        actor.item_cooldowns.insert(7, 5000);
    }
    run(&mut sim, direct_damage(2, 1, 100));
    // A monster's damage is not part of the duel, so it stays.
    spawn_monster(&mut sim, 50, "bee", Point::new(500, 0, 0));
    let before = sim.combat.actor(1).unwrap().hp;
    run(&mut sim, direct_damage(50, 1, 40));
    let lost = before - sim.combat.actor(1).unwrap().hp;
    assert!(lost > 0);
    run(&mut sim, direct_damage(1, 2, 10_000));
    assert_eq!(sim.combat.actor(1).unwrap().hp, 320 - lost);
    assert_eq!(sim.combat.actor(2).unwrap().hp, 150);
    assert!(!sim.combat.actor(2).unwrap().dead);
    assert_eq!(sim.combat.actor(2).unwrap().duel_hp, None);
    // Cooldowns are not refreshed by the duel.
    for id in [1, 2] {
        let actor = sim.combat.actor(id).unwrap();
        assert_eq!(actor.gcd_until, 900);
        assert_eq!(actor.next_attack, 950);
        assert_eq!(actor.item_cooldowns.get(&7), Some(&5000));
    }
}

#[test]
fn the_duel_area_forfeits_whoever_stays_out_longest() {
    let inside = Some(Point::new(500, 0, 0));
    let outside = Some(Point::new(60_000, 0, 0));
    let place = |sim: &mut Sim, id: i64, point: Option<Point>| {
        sim.combat.actor_mut(id).unwrap().point = point;
    };
    let mut sim = duel_pair();
    accept_duel(&mut sim);
    // The area is centred between the two, and both see the same one.
    assert_eq!(sim.combat.actor(1).unwrap().duel_start, inside);
    assert_eq!(sim.combat.actor(2).unwrap().duel_start, inside);
    place(&mut sim, 1, Some(Point::new(50_400, 0, 0)));
    duel_turn(&mut sim, 5, [1, 2]);
    assert_eq!(sim.combat.actor(1).unwrap().duel_leave, 0);

    // Coming back in time resets the countdown.
    place(&mut sim, 1, outside);
    duel_turn(&mut sim, 10, [1, 2]);
    assert_eq!(sim.combat.actor(1).unwrap().duel_leave, 310);
    place(&mut sim, 2, outside);
    duel_turn(&mut sim, 100, [1, 2]);
    place(&mut sim, 1, inside);
    duel_turn(&mut sim, 305, [1, 2]);
    assert_eq!(sim.combat.actor(1).unwrap().duel_leave, 0);
    // Hero 1 left first but returned, so hero 2 is now the first to run out.
    place(&mut sim, 1, outside);
    duel_turn(&mut sim, 310, [1, 2]);
    assert!(sim.combat.actor(2).unwrap().duel_start.is_some());
    duel_turn(&mut sim, 400, [1, 2]);
    let message = |sim: &Sim, id| sim.combat.actor(id).unwrap().message.clone();
    assert_eq!(message(&sim, 2), "Duel lost: you left the duel area");
    assert_eq!(
        message(&sim, 1),
        "Duel won: your opponent left the duel area"
    );

    // Leaving together has no loser.
    let mut sim = duel_pair();
    accept_duel(&mut sim);
    place(&mut sim, 1, outside);
    place(&mut sim, 2, outside);
    duel_turn(&mut sim, 5, [1, 2]);
    duel_turn(&mut sim, 305, [1, 2]);
    assert_eq!(message(&sim, 1), "Duel ended");
    assert_eq!(message(&sim, 2), "Duel ended");

    // Too far apart to share one area.
    let mut sim = duel_pair();
    place(&mut sim, 1, Some(Point::new(150_000, 0, 0)));
    accept_duel(&mut sim);
    assert!(sim.combat.actor(1).unwrap().duel_start.is_none());
}
