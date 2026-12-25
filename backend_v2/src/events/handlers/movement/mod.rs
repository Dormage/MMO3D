//! Routes each movement event to one handler file.

use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::sim::state::Sim;

pub(crate) use manual::begin as manual_move;

mod advance;
mod advance_requested;
mod approach_requested;
mod arrived;
mod blink_requested;
mod charge_requested;
mod chase_requested;
mod dash_requested;
mod despawn;
mod despawned;
mod manual;
mod move_rejected;
mod move_requested;
mod move_started;
mod move_stopped;
mod push_requested;
mod relocate;
mod restore;
mod revive;
mod spawn;
mod spawn_failed;
mod support;
mod spawned;
mod speed_changed;
mod stop_rejected;
mod stop_requested;
mod teleport;
mod teleport_rejected;
mod teleported;
mod tick;
mod tile_changed;

pub fn handle(sim: &mut Sim, event: MovementEvent) -> Result<Vec<Event>> {
    match event {
        MovementEvent::Spawn { id, region } => spawn::handle(sim, id, region),
        MovementEvent::Restore {
            id,
            region,
            location,
        } => restore::handle(sim, id, region, location),
        MovementEvent::Teleport {
            id,
            origin,
            destination,
        } => teleport::handle(sim, id, origin, destination),
        MovementEvent::MoveRequested {
            id,
            destination,
            tick,
        } => move_requested::handle(sim, id, destination, tick),
        MovementEvent::StopRequested { id, tick } => stop_requested::handle(sim, id, tick),
        MovementEvent::ChaseRequested { id, target, tick } => {
            chase_requested::handle(sim, id, target, tick)
        }
        MovementEvent::ApproachRequested { id, target, tick } => {
            approach_requested::handle(sim, id, target, tick)
        }
        MovementEvent::PushRequested {
            id,
            source,
            tick,
            tiles,
        } => push_requested::handle(sim, id, source, tick, tiles),
        MovementEvent::Relocate { id, destination } => relocate::handle(sim, id, destination),
        MovementEvent::DashRequested { id, tiles } => dash_requested::handle(sim, id, tiles),
        MovementEvent::BlinkRequested { id, tiles, effect } => {
            blink_requested::handle(sim, id, tiles, effect)
        }
        MovementEvent::AdvanceRequested {
            id,
            action_id,
            key,
            target,
            tiles,
        } => advance_requested::handle(sim, id, action_id, key, target, tiles),
        MovementEvent::ChargeRequested {
            id,
            action_id,
            key,
            target,
            range,
        } => charge_requested::handle(sim, id, action_id, key, target, range),
        MovementEvent::Despawn { id } => despawn::handle(sim, id),
        MovementEvent::Revive { id } => revive::handle(sim, id),
        MovementEvent::SpeedChanged { id, percent } => speed_changed::handle(sim, id, percent),
        MovementEvent::Tick { tick } => tick::handle(sim, tick),
        MovementEvent::Advance { id, tick } => advance::handle(sim, id, tick),
        MovementEvent::Spawned { id, region } => spawned::handle(sim, id, region),
        MovementEvent::SpawnFailed { id } => spawn_failed::handle(sim, id),
        MovementEvent::Teleported {
            id,
            origin,
            destination,
        } => teleported::handle(sim, id, origin, destination),
        MovementEvent::TeleportRejected { id } => teleport_rejected::handle(sim, id),
        MovementEvent::MoveStarted { id, owner } => move_started::handle(sim, id, owner),
        MovementEvent::MoveRejected { id } => move_rejected::handle(sim, id),
        MovementEvent::MoveStopped { id } => move_stopped::handle(sim, id),
        MovementEvent::StopRejected { id } => stop_rejected::handle(sim, id),
        MovementEvent::TileChanged { id, position } => tile_changed::handle(sim, id, position),
        MovementEvent::Arrived { id } => arrived::handle(sim, id),
        MovementEvent::Despawned { id } => despawned::handle(sim, id),
    }
}

#[cfg(test)]
mod tests {
    use std::path::Path;
    use std::sync::Arc;

    use super::*;
    use crate::config::Config;
    use crate::content::Catalogs;
    use crate::content::combat::CombatCatalog;
    use crate::content::items::ItemCatalog;
    use crate::content::monsters::MonsterCatalog;
    use crate::content::quests::QuestCatalog;
    use crate::events::handlers::dispatch;
    use crate::events::{CombatEvent, Engine, Metrics, TickEvent};
    use crate::game::combat::state::actor::Combatant;
    use crate::game::models::movement::MovementOwner;
    use crate::game::models::nav::Point;
    use crate::game::models::position::WorldPosition;
    use crate::game::services::travel as step;
    use crate::game::services::world::{World, WorldResult};
    use crate::protocol::net::ConnectionRegistry;
    use crate::sim::state::SimServices;
    use crate::sim::status::LiveStatus;
    use crate::storage::Store;
    use crate::storage::market::BlackMarket;

    fn sim_and_target() -> (Sim, WorldPosition) {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let directory = tempfile::tempdir().unwrap();
        let db = directory.path().join("movement.sqlite");
        let config = Arc::new(
            Config::from_args([
                "--root".to_string(),
                root.display().to_string(),
                "--db".to_string(),
                db.display().to_string(),
            ])
            .unwrap(),
        );
        let maps_dir = root.join("backend_v2/maps");
        let world = World::load_regions(&maps_dir, &["town"]).unwrap();
        let destination = WorldPosition::new(250, -25_750);
        let store = Arc::new(Store::open(config.db_path.clone()).unwrap());
        let market = Arc::new(
            BlackMarket::load(store.clone(), &root.join("data/black_market.json")).unwrap(),
        );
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
        let sim = Sim::new(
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
        (sim, destination)
    }

    fn hero_in_world(sim: &mut Sim, id: i64) -> Point {
        assert!(matches!(
            sim.world.spawn(id, "town"),
            WorldResult::Spawned
        ));
        let point = sim.world.snapshot(id).unwrap().position;
        let mut actor = Combatant::new_hero(id, "Hero", Some(point));
        actor.region = Some("town".to_string());
        sim.combat.insert_actor(actor);
        point
    }

    fn direction_with_room(sim: &Sim, from: Point, tiles: i32) -> (i32, i32) {
        let map = sim.world.map("town").unwrap();
        for direction in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)] {
            let path = step::step_points(map, from, direction, tiles, |_| false);
            if path.len() == tiles as usize {
                return direction;
            }
        }
        panic!("town has no clear {tiles}-tile direction from {from:?}");
    }

    fn set_direction(sim: &mut Sim, id: i64, from: Point, direction: (i32, i32), tiles: i32) {
        let map = sim.world.map("town").unwrap();
        let path = step::step_points(map, from, direction, tiles, |_| false);
        assert_eq!(path.len(), tiles as usize);
        assert!(sim.world.start_forced_path(id, &path, 0));
        assert!(sim.world.stop_any(id, 0));
    }

    fn settle(sim: &mut Sim, id: i64) -> Point {
        let mut tick = 1;
        while sim.world.snapshot(id).unwrap().moving {
            sim.world.advance(id, tick);
            tick += 1;
            assert!(tick < 200, "movement did not settle");
        }
        sim.world.snapshot(id).unwrap().position
    }

    fn expected_tile(from: Point, direction: (i32, i32), tiles: i32) -> (i32, i32) {
        let tile = from.horizontal().tile_position();
        (tile.x + direction.0 * tiles, tile.y + direction.1 * tiles)
    }

    #[test]
    fn dash_steps_three_tiles() {
        let (mut sim, _) = sim_and_target();
        let start = hero_in_world(&mut sim, 1);
        let direction = direction_with_room(&sim, start, 3);
        set_direction(&mut sim, 1, start, direction, 3);

        dispatch(
            &mut sim,
            Event::Movement(MovementEvent::DashRequested { id: 1, tiles: 3 }),
        )
        .unwrap();
        assert!(sim.world.snapshot(1).unwrap().moving);
        let end = settle(&mut sim, 1);
        assert_eq!(
            step::tile_key(end),
            expected_tile(start, direction, 3)
        );
    }

    #[test]
    fn dash_stops_before_an_occupied_tile() {
        let (mut sim, _) = sim_and_target();
        let start = hero_in_world(&mut sim, 1);
        let direction = direction_with_room(&sim, start, 3);
        set_direction(&mut sim, 1, start, direction, 3);
        let map = sim.world.map("town").unwrap();
        let path = step::step_points(map, start, direction, 3, |_| false);
        let occupied_tile = expected_tile(start, direction, 2);
        let blocker_point = *path
            .iter()
            .find(|point| step::tile_key(**point) == occupied_tile)
            .expect("blocked tile");
        let mut blocker = Combatant::new_hero(2, "Blocker", Some(blocker_point));
        blocker.region = Some("town".to_string());
        sim.combat.insert_actor(blocker);

        dispatch(
            &mut sim,
            Event::Movement(MovementEvent::DashRequested { id: 1, tiles: 3 }),
        )
        .unwrap();
        assert!(sim.world.snapshot(1).unwrap().moving);
        let end = settle(&mut sim, 1);
        assert_eq!(
            step::tile_key(end),
            expected_tile(start, direction, 1)
        );
    }

    #[test]
    fn blink_teleports_four_tiles() {
        let (mut sim, _) = sim_and_target();
        let start = hero_in_world(&mut sim, 1);
        let direction = direction_with_room(&sim, start, 4);
        set_direction(&mut sim, 1, start, direction, 4);

        dispatch(
            &mut sim,
            Event::Movement(MovementEvent::BlinkRequested {
                id: 1,
                tiles: 4,
                effect: None,
            }),
        )
        .unwrap();
        let snapshot = sim.world.snapshot(1).unwrap();
        assert!(!snapshot.moving);
        assert_eq!(
            step::tile_key(snapshot.position),
            expected_tile(start, direction, 4)
        );
    }

    #[test]
    fn blink_stops_before_an_occupied_tile() {
        let (mut sim, _) = sim_and_target();
        let start = hero_in_world(&mut sim, 1);
        let direction = direction_with_room(&sim, start, 4);
        set_direction(&mut sim, 1, start, direction, 4);
        let map = sim.world.map("town").unwrap();
        let path = step::step_points(map, start, direction, 4, |_| false);
        let occupied_tile = expected_tile(start, direction, 2);
        let blocker_point = *path
            .iter()
            .find(|point| step::tile_key(**point) == occupied_tile)
            .expect("blocked tile");
        let mut blocker = Combatant::new_hero(2, "Blocker", Some(blocker_point));
        blocker.region = Some("town".to_string());
        sim.combat.insert_actor(blocker);

        dispatch(
            &mut sim,
            Event::Movement(MovementEvent::BlinkRequested {
                id: 1,
                tiles: 4,
                effect: None,
            }),
        )
        .unwrap();
        let snapshot = sim.world.snapshot(1).unwrap();
        assert!(!snapshot.moving);
        assert_eq!(
            step::tile_key(snapshot.position),
            expected_tile(start, direction, 1)
        );
    }

    #[test]
    fn movement_logic_runs_as_events_in_tick_order() {
        let (mut sim, destination) = sim_and_target();
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        let mut names = Vec::new();
        engine.enqueue(Event::Movement(MovementEvent::Spawn {
            id: 1,
            region: "town".to_string(),
        }));
        engine.enqueue(Event::Movement(MovementEvent::SpeedChanged {
            id: 1,
            percent: 250,
        }));
        engine.enqueue(Event::Movement(MovementEvent::MoveRequested {
            id: 1,
            destination,
            tick: 0,
        }));
        engine.drain(0, &mut |event| {
            names.push(event.name());
            dispatch(&mut sim, event)
        });
        assert!(names.contains(&"movement.spawned"));
        assert!(names.contains(&"movement.move_started"));

        for _ in 0..5000 {
            let tick = sim.tick;
            engine.enqueue(Event::Tick(TickEvent::Tick { tick }));
            engine.drain(tick, &mut |event| {
                names.push(event.name());
                dispatch(&mut sim, event)
            });
            sim.tick += 1;
            if names.contains(&"movement.arrived") {
                break;
            }
        }
        let tile_changed = names
            .iter()
            .position(|name| *name == "movement.tile_changed")
            .expect("tile changed");
        let arrived = names
            .iter()
            .position(|name| *name == "movement.arrived")
            .expect("arrived");
        assert!(tile_changed < arrived);
        assert_eq!(sim.world.snapshot(1).unwrap().owner, MovementOwner::None);
    }
}
