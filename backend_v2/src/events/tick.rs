use crate::events::macros::event_enum;

event_enum! {
    /// Work scheduled by the 100 Hz simulation loop.
    ///
    /// `tick` is the zero-based tick count, matching Java `GameLoop.getTickCount()`
    /// and `EventContext.currentTick()`. The listener tick value passed to
    /// `onTick` is one larger and is passed explicitly where a stage needs it.
    pub enum TickEvent ["tick"] {
        Tick = "tick" { tick: u64 },
        CombatStart = "combat_start" {
            tick: u64,
            remaining: Option<Vec<String>>,
            moving: Vec<i64>,
        },
        CombatHero = "combat_hero" {
            tick: u64,
            region: String,
            heroes: Vec<i64>,
            hero_index: usize,
            remaining: Vec<String>,
            moving: Vec<i64>,
        },
        CombatMobs = "combat_mobs" {
            tick: u64,
            region: String,
            remaining: Vec<String>,
            moving: Vec<i64>,
        },
        CombatFrames = "combat_frames" { tick: u64, moving: Vec<i64> },
    }
}
