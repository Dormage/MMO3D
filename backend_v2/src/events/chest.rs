use crate::events::inventory::InventoryRequest;
use crate::events::macros::event_enum;

event_enum! {
    /// Treasure chests. The first `open` fills the chest and schedules its
    /// `despawn`; whatever is still inside then is deleted.
    pub enum ChestEvent ["chest"] {
        /// A hero reached the chest. Opening it again only shows the contents.
        Open = "open" {
            hero: i64,
            chest: i64,
        },
        /// Move one entry into the bag. `uid` 0 is the gold.
        Take = "take" {
            request: InventoryRequest,
            chest: i64,
            uid: i64,
            dest: String,
        },
        TakeAll = "take_all" {
            request: InventoryRequest,
            chest: i64,
        },
        /// The hero closed the window.
        Close = "close" {
            hero: i64,
            chest: i64,
        },
        /// The contents changed: refresh every viewer, or despawn when empty.
        Changed = "changed" {
            chest: i64,
        },
        /// Destroy the leftovers and remove the chest. The population then
        /// schedules the next one.
        Despawn = "despawn" {
            chest: i64,
        },
    }
}
