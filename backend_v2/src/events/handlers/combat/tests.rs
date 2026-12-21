use std::path::Path;
use std::sync::Arc;

use crate::config::Config;
use crate::content::Catalogs;
use crate::content::combat::CombatCatalog;
use crate::content::items::ItemCatalog;
use crate::content::monsters::MonsterCatalog;
use crate::content::quests::QuestCatalog;
use crate::events::handlers::dispatch;
use crate::events::{CombatEvent, Engine, Event, Metrics};
use crate::game::combat::core::{actions, effects};
use crate::game::combat::state::action::{ActionSource, ActionState};
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::effect::{EffectApply, EffectInstance};
use crate::game::models::nav::Point;
use crate::game::services::world::World;
use crate::net::ConnectionRegistry;
use crate::sim::state::{Sim, SimServices};
use crate::sim::status::LiveStatus;
use crate::storage::Store;
use crate::storage::market::BlackMarket;

fn sim() -> Sim {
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
    let world = World::load_regions(&root.join("server/maps"), &["town"]).unwrap();
    let store = Arc::new(Store::open(config.db_path.clone()).unwrap());
    let market =
        Arc::new(BlackMarket::load(store.clone(), &root.join("data/black_market.json")).unwrap());
    let catalogs = Arc::new(Catalogs {
        combat: Arc::new(CombatCatalog::load(root.join("data")).unwrap()),
        items: Arc::new(
            ItemCatalog::load(
                root.join("server/inventory.json"),
                root.join("data/crafting.json"),
                root.join("data/equipment.json"),
            )
            .unwrap(),
        ),
        monsters: Arc::new(MonsterCatalog::load(root.join("data"), root.join("server")).unwrap()),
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

fn start(sim: &mut Sim, key: &str, tier: i32, slot: u8, end_tick: u64) {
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

fn drain(sim: &mut Sim, engine: &mut Engine, at: u64) -> Vec<&'static str> {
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
    assert!(sim.combat.actor(1).unwrap().action.is_none());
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
    let apply = EffectApply::from_definition(&definition, 1, 1, 1, 1, 0, 0);
    run(
        &mut sim,
        Event::Combat(CombatEvent::EffectApplyRequested { apply }),
    );
    sim.combat.actor_mut(1).unwrap().hp = 100;
    start(&mut sim, "guard_cut_t1", 1, 1, 0);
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
    let apply = EffectApply::from_definition(&definition, 1, 1, 1, 1, 0, 0);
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
    let definition = sim.catalogs.combat.effect("guard_cut").unwrap().clone();
    let apply = EffectApply::from_definition(
        &definition,
        1,
        2,
        1,
        1,
        crate::game::combat::core::time::duration_ticks(definition.duration_ms),
        crate::game::combat::core::time::period_ticks(definition.period_ms),
    );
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
fn action_start_commits_and_resolves_on_its_ticks() {
    let mut sim = duel();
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
    assert!(actor.cooldowns.contains_key("guard_cut_t1"));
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
fn target_request_schedules_the_basic_attack() {
    let mut sim = duel();
    {
        let hero = sim.combat.actor_mut(1).unwrap();
        hero.target = None;
        hero.target_generation = 0;
        hero.abilities
            .insert(0, "auto_attack_longsword_t1".to_string());
    }
    let mut engine = Engine::new(Arc::new(Metrics::disabled()));
    engine.enqueue(Event::Combat(CombatEvent::TargetRequested {
        conn: None,
        sequence: 0,
        actor: 1,
        target: 2,
        action_id: None,
    }));
    drain(&mut sim, &mut engine, 0);
    assert!(sim.combat.actor(1).unwrap().action.is_some());
    assert_eq!(sim.combat.actor(2).unwrap().hp, 500);
    sim.tick = 35;
    drain(&mut sim, &mut engine, 35);
    assert!(sim.combat.actor(1).unwrap().action.is_none());
    assert!(sim.combat.actor(2).unwrap().hp < 500);
}
