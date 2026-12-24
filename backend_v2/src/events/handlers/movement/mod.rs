//! Routes each movement event to one handler file.

use anyhow::Result;

use crate::events::{Event, MovementEvent};
use crate::sim::state::Sim;

pub(crate) use manual::begin as manual_move;

mod advance;
mod approach_requested;
mod arrived;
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
        MovementEvent::PushRequested { id, source, tick } => {
            push_requested::handle(sim, id, source, tick)
        }
        MovementEvent::Relocate { id, destination } => relocate::handle(sim, id, destination),
        MovementEvent::DashRequested {
            id,
            target,
            metres,
            heading,
            effect,
        } => dash_requested::handle(sim, id, target, metres, heading, effect),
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
    use crate::events::{Engine, Metrics, TickEvent};
    use crate::game::models::movement::MovementOwner;
    use crate::game::models::position::WorldPosition;
    use crate::game::services::world::World;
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
