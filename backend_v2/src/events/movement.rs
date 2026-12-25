use crate::events::macros::event_enum;
use crate::game::models::movement::{Location, MovementOwner};
use crate::game::models::nav::Point;
use crate::game::models::position::WorldPosition;

event_enum! {
    /// Authoritative movement commands, tick advances, and resulting facts.
    ///
    /// Path planning and edge arithmetic are ordinary helpers. These events are
    /// the only way gameplay code requests a state change or observes one.
    pub enum MovementEvent ["movement"] {
        Spawn = "spawn" { id: i64, region: String },
        Restore = "restore" { id: i64, region: String, location: Option<Location> },
        Teleport = "teleport" { id: i64, origin: String, destination: String },
        MoveRequested = "move_requested" { id: i64, destination: WorldPosition, tick: i64 },
        StopRequested = "stop_requested" { id: i64, tick: i64 },
        ChaseRequested = "chase_requested" { id: i64, target: Point, tick: i64 },
        ApproachRequested = "approach_requested" { id: i64, target: Point, tick: i64 },
        PushRequested = "push_requested" { id: i64, source: Point, tick: i64, tiles: i32 },
        Relocate = "relocate" { id: i64, destination: Point },
        DashRequested = "dash_requested" { id: i64, tiles: i32 },
        BlinkRequested = "blink_requested" { id: i64, tiles: i32, effect: Option<(String, i32)> },
        AdvanceRequested = "advance_requested" { id: i64, action_id: u64, key: String, target: Option<i64>, tiles: i32 },
        ChargeRequested = "charge_requested" { id: i64, action_id: u64, key: String, target: i64, range: f64 },
        Despawn = "despawn" { id: i64 },
        Revive = "revive" { id: i64 },
        SpeedChanged = "speed_changed" { id: i64, percent: i32 },
        Tick = "tick" { tick: i64 },
        Advance = "advance" { id: i64, tick: i64 },
        Spawned = "spawned" { id: i64, region: String },
        SpawnFailed = "spawn_failed" { id: i64 },
        Teleported = "teleported" { id: i64, origin: String, destination: String },
        TeleportRejected = "teleport_rejected" { id: i64 },
        MoveStarted = "move_started" { id: i64, owner: MovementOwner },
        MoveRejected = "move_rejected" { id: i64 },
        MoveStopped = "move_stopped" { id: i64 },
        StopRejected = "stop_rejected" { id: i64 },
        TileChanged = "tile_changed" { id: i64, position: WorldPosition },
        Arrived = "arrived" { id: i64 },
        Despawned = "despawned" { id: i64 },
    }
}
