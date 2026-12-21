use crate::events::macros::event_enum;

event_enum! {
    /// Work scheduled by the 100 Hz simulation loop.
    ///
    /// `tick` is the zero-based tick count, matching Java `GameLoop.getTickCount()`
    /// and `EventContext.currentTick()`. The listener tick value passed to
    /// `onTick` is one larger and is passed explicitly where a stage needs it.
    pub enum TickEvent ["tick"] {
        Tick = "tick" { tick: u64 },
        CombatFrames = "combat_frames" { tick: u64, moving: Vec<i64> },
    }
}
