use crate::events::macros::event_enum;

event_enum! {
    /// Social maintenance driven by the game clock.
    pub enum SocialEvent ["social"] {
        Tick = "tick" {
            tick: u64,
        },
    }
}
