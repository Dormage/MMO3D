use crate::events::macros::event_enum;
use crate::ids::ConnId;

event_enum! {
    /// Client combat commands and their direct battle consequences.
    pub enum CombatEvent ["combat"] {
        AttackTargetRequested = "attack_target_requested" {
            conn: ConnId,
            sequence: u16,
            target: i32,
        },
        TargetEntityRequested = "target_entity_requested" {
            conn: ConnId,
            sequence: u16,
            target: i32,
        },
        UseGearSkillRequested = "use_gear_skill_requested" {
            conn: ConnId,
            sequence: u16,
            slot: u8,
            dx: i16,
            dz: i16,
            target: Option<i32>,
        },
        DuelRequested = "duel_requested" {
            conn: ConnId,
            sequence: u16,
            target: i32,
        },
        DuelResponded = "duel_responded" {
            conn: ConnId,
            sequence: u16,
            target: i32,
            accept: bool,
        },
        AbilityUnavailable = "ability_unavailable" {
            conn: ConnId,
            slot: u8,
            target: Option<i32>,
        },
    }
}
