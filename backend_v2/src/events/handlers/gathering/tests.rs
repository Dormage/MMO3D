use std::path::Path;
use std::sync::Arc;

use rusqlite::params;

use super::advance_work;
use crate::config::Config;
use crate::content::Catalogs;
use crate::content::combat::CombatCatalog;
use crate::content::items::ItemCatalog;
use crate::content::monsters::MonsterCatalog;
use crate::content::quests::QuestCatalog;
use crate::events::handlers::dispatch;
use crate::events::{Engine, Event, GatheringEvent, Metrics, TickEvent};
use crate::game::combat::state::Combatant;
use crate::game::models::combat::Hero;
use crate::game::models::inventory::{Bag, Inventory};
use crate::game::models::nav::Point;
use crate::game::services::gathering::GatheringWorld;
use crate::game::services::world::World;
use crate::sim::state::{Sim, SimServices};
use crate::sim::status::LiveStatus;
use crate::storage::Store;
use crate::storage::market::BlackMarket;

struct Fixture {
    sim: Sim,
    _directory: tempfile::TempDir,
}

fn fixture() -> Fixture {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
    let directory = tempfile::tempdir().unwrap();
    let db = directory.path().join("gathering.sqlite");
    let config = Arc::new(
        Config::from_args([
            "--root".to_string(),
            root.display().to_string(),
            "--db".to_string(),
            db.display().to_string(),
        ])
        .unwrap(),
    );
    let world = World::load_regions(&root.join("backend_v2/maps"), &["town"]).unwrap();
    let gathering = GatheringWorld::load(&root.join("backend_v2/tests/data"), &world).unwrap();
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
        Arc::new(crate::protocol::net::ConnectionRegistry::new()),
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
    sim.gathering = gathering;
    sim.now_ms = 1_000_000;
    Fixture {
        sim,
        _directory: directory,
    }
}

fn add_hero(sim: &mut Sim, tool: Option<&str>) -> i64 {
    let id = 1;
    let mut bag = Bag::default();
    if let Some(key) = tool {
        let item = bag.mint(key, 1, 1, &sim.catalogs.items).unwrap();
        bag.slots.insert("main_hand".to_string(), item);
    }
    {
        let connection = sim.store.connect().unwrap();
        connection
            .execute(
                "INSERT OR IGNORE INTO accounts(id,username,password) VALUES(?1,?2,'')",
                params![id, "tester"],
            )
            .unwrap();
        connection
            .execute(
                "INSERT OR IGNORE INTO characters(id,account_id,name,region,look) VALUES(?1,?1,?2,'town',0)",
                params![id, "Hero"],
            )
            .unwrap();
    }
    let snapshot = serde_json::to_string(&bag).unwrap();
    sim.store.inventory(id, &snapshot).unwrap();
    let inventory = Inventory::new(id, bag);
    sim.inventories.insert(id, inventory.clone());
    sim.heroes
        .insert(id, Hero::new(id, &inventory, &sim.catalogs.items));
    let mut actor = Combatant::new_hero(id, "Hero".to_string(), Some(Point::new(0, 0, 0)));
    actor.region = Some("town".to_string());
    sim.combat.insert_actor(actor);
    assert_eq!(
        sim.world.spawn(id, "town"),
        crate::game::services::world::WorldResult::Spawned
    );
    id
}

/// Put the player on a node and return the node's current life id.
fn place_at_node(sim: &mut Sim, id: i64, kind: &str) -> i64 {
    for row in sim.gathering.snapshot("town") {
        if row.kind != kind {
            continue;
        }
        let Some(point) = sim
            .gathering
            .node("town", row.id)
            .and_then(|node| node.point())
        else {
            continue;
        };
        if !sim.world.approach_resource(id, point, 1) {
            continue;
        }
        for tick in 2..20_000 {
            if !sim
                .world
                .snapshot(id)
                .is_some_and(|snapshot| snapshot.moving)
            {
                break;
            }
            sim.world.advance(id, tick);
        }
        sim.world.relocate(id, point);
        if sim
            .world
            .snapshot(id)
            .is_some_and(|snapshot| snapshot.position == point)
        {
            return row.id;
        }
    }
    panic!("no reachable {kind} node");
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

fn request(sim: &mut Sim, actor: i64, resource: i64) -> Vec<&'static str> {
    run(
        sim,
        Event::Gathering(GatheringEvent::Request { actor, resource }),
    )
}

#[test]
fn loads_every_configured_site_and_reports_only_live_rows() {
    let fixture = fixture();
    let rows = fixture.sim.gathering.snapshot("town");
    assert_eq!(rows.len(), 20);
    assert!(rows.iter().all(|row| row.hp == 10 && row.worker == 0));
    for (index, row) in rows.iter().enumerate() {
        assert!(rows[index + 1..].iter().all(|other| other.id != row.id));
    }
    assert!(rows.iter().any(|row| row.kind == "wood"));
    assert!(rows.iter().any(|row| row.kind == "ore"));
}

#[test]
fn request_without_the_matching_tool_explains_what_to_equip() {
    let mut fx = fixture();
    let actor = add_hero(&mut fx.sim, Some("pickaxe"));
    let wood = place_at_node(&mut fx.sim, actor, "wood");
    request(&mut fx.sim, actor, wood);
    let actor_ref = fx.sim.combat.actor(actor).unwrap();
    assert_eq!(actor_ref.message, "Equip a woodcutting axe");
    assert_eq!(actor_ref.gathering, None);

    let mut fx = fixture();
    let actor = add_hero(&mut fx.sim, Some("woodcutting_axe"));
    let ore = place_at_node(&mut fx.sim, actor, "ore");
    request(&mut fx.sim, actor, ore);
    assert_eq!(
        fx.sim.combat.actor(actor).unwrap().message,
        "Equip a pickaxe"
    );
}

#[test]
fn request_zero_cancels_work_and_releases_the_worker() {
    let mut fixture = fixture();
    let actor = add_hero(&mut fixture.sim, Some("woodcutting_axe"));
    let node = place_at_node(&mut fixture.sim, actor, "wood");
    request(&mut fixture.sim, actor, node);
    assert_eq!(
        fixture.sim.combat.actor(actor).unwrap().gathering,
        Some(node)
    );

    fixture.sim.tick = 0;
    assert!(advance_work(&mut fixture.sim, actor).is_empty());
    let worker = fixture.sim.gathering.node("town", node).unwrap().worker;
    assert_eq!(worker, actor);

    // Repeating the same request is ignored before any cancellation.
    let repeated = request(&mut fixture.sim, actor, node);
    assert_eq!(repeated, ["gathering.request"]);
    assert_eq!(
        fixture.sim.combat.actor(actor).unwrap().gathering,
        Some(node)
    );

    request(&mut fixture.sim, actor, 0);
    assert_eq!(fixture.sim.combat.actor(actor).unwrap().gathering, None);
    let node_ref = fixture.sim.gathering.node("town", node).unwrap();
    assert_eq!(node_ref.worker, 0);
    assert_eq!(node_ref.start, 0);
    assert_eq!(node_ref.contact, 0);
    assert_eq!(node_ref.tool, 0);
    assert_eq!(node_ref.hp, 10);
}

#[test]
fn completed_wood_cycle_drops_logs_and_depletes_the_node() {
    let mut fixture = fixture();
    let actor = add_hero(&mut fixture.sim, Some("woodcutting_axe"));
    let node = place_at_node(&mut fixture.sim, actor, "wood");
    request(&mut fixture.sim, actor, node);
    fixture.sim.gathering.node_mut("town", node).unwrap().hp = 1;

    fixture.sim.tick = 0;
    assert!(advance_work(&mut fixture.sim, actor).is_empty());
    let node_ref = fixture.sim.gathering.node("town", node).unwrap();
    assert_eq!(node_ref.worker, actor);
    assert_eq!(node_ref.start, 0);
    assert_eq!(node_ref.contact, 72);
    assert_eq!(node_ref.next, 120);

    fixture.sim.tick = 72;
    let events = advance_work(&mut fixture.sim, actor);
    assert!(
        events
            .iter()
            .any(|event| event.name() == "inventory.gathered")
    );
    let actor_ref = fixture.sim.combat.actor(actor).unwrap();
    assert_eq!(actor_ref.gathering, None);
    assert!(actor_ref.message.starts_with("Wood logs \u{00d7}"));
    assert!(actor_ref.message.ends_with(" dropped"));
    assert!(fixture.sim.heroes.get(&actor).unwrap().loot);

    let inventory = fixture.sim.inventories.get(&actor).unwrap();
    let drop = inventory.bag.drops.values().next().unwrap();
    let item = drop.item.as_ref().unwrap();
    assert_eq!(item.key, "wood_log");
    assert!((1..=3).contains(&item.count));
    let item_count = item.count;

    let node_ref = fixture.sim.gathering.node_mut("town", node).unwrap();
    assert_eq!(node_ref.hp, 0);
    assert_eq!(node_ref.worker, 0);
    assert_eq!(node_ref.due, 72 + 2500);

    fixture.sim.tick = 2572;
    run(
        &mut fixture.sim,
        Event::Gathering(GatheringEvent::Respawn { tick: 2573 }),
    );
    let rows = fixture.sim.gathering.snapshot("town");
    assert!(rows.iter().all(|row| row.id != node));
    let refilled = rows
        .iter()
        .find(|row| row.id > node && row.hp == 10)
        .expect("depleted node was refilled under a new id");
    assert_eq!(refilled.worker, 0);
    crate::game::services::resource_flow::flush(&mut fixture.sim);
    let flow = fixture.sim.store.resource_flow(0).unwrap();
    assert_eq!(flow.len(), 1);
    assert_eq!(
        (flow[0].resource.as_str(), flow[0].region.as_str()),
        ("wood", "town")
    );
    assert_eq!(
        (
            flow[0].flow.spawned,
            flow[0].flow.finished,
            flow[0].flow.farmed
        ),
        (1, 1, i64::from(item_count))
    );
}

#[test]
fn failed_drop_save_leaves_health_and_releases_the_worker() {
    let mut fixture = fixture();
    let actor = add_hero(&mut fixture.sim, Some("woodcutting_axe"));
    let node = place_at_node(&mut fixture.sim, actor, "wood");
    request(&mut fixture.sim, actor, node);
    fixture.sim.gathering.node_mut("town", node).unwrap().hp = 1;
    fixture.sim.tick = 0;
    assert!(advance_work(&mut fixture.sim, actor).is_empty());
    fixture.sim.tick = 72;
    // Force the compare-and-swap to fail while the DB still holds revision 0.
    fixture.sim.inventories.get_mut(&actor).unwrap().bag.rev = 99;
    let events = advance_work(&mut fixture.sim, actor);
    assert!(events.is_empty());
    let actor_ref = fixture.sim.combat.actor(actor).unwrap();
    assert_eq!(actor_ref.message, "Could not save the drop. Try again.");
    assert_eq!(actor_ref.gathering, None);
    let node_ref = fixture.sim.gathering.node_mut("town", node).unwrap();
    assert_eq!(node_ref.hp, 1);
    assert_eq!(node_ref.worker, 0);
    assert_eq!(node_ref.contact, 0);
}

#[test]
fn tick_schedules_one_refill_after_population_on_five_tick_steps() {
    let mut fixture = fixture();
    let actor = add_hero(&mut fixture.sim, None);
    let node = place_at_node(&mut fixture.sim, actor, "ore");
    fixture.sim.gathering.node_mut("town", node).unwrap().hp = 0;
    fixture.sim.gathering.node_mut("town", node).unwrap().due = 0;
    fixture.sim.tick = 4;
    let names = run(&mut fixture.sim, Event::Tick(TickEvent::Tick { tick: 4 }));
    assert_eq!(
        names
            .iter()
            .filter(|name| **name == "gathering.respawn")
            .count(),
        1
    );
    let rows = fixture.sim.gathering.snapshot("town");
    assert!(
        rows.iter()
            .any(|row| row.kind == "ore" && row.id > node && row.hp == 10)
    );
}
