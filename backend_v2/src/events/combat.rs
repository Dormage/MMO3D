use crate::events::macros::event_enum;
use crate::game::combat::state::action::{DamageOrigin, DamageSpec};
use crate::game::combat::state::effect::{EffectApply, EffectId, EffectRemoval};
use crate::game::models::nav::Point;
use crate::ids::ConnId;

/// How a duel ends and which message each side receives.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DuelOutcome {
    Defeat,
    /// The named hero left the duel area and did not come back.
    Forfeit,
    Ended,
    Declined,
    Unavailable,
    InvitationExpired,
}

event_enum! {
    /// Combat commands, lifecycle triggers, and state change requests.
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
        DuelEndRequested = "duel_end_requested" {
            actor: i64,
            outcome: DuelOutcome,
        },
        ActionStarted = "action_started" {
            actor: i64,
            action_id: u64,
        },
        ActionCommitted = "action_committed" {
            actor: i64,
            action_id: u64,
        },
        ActionResolved = "action_resolved" {
            actor: i64,
            action_id: u64,
        },
        MonsterActionResolved = "monster_action_resolved" {
            actor: i64,
            action_id: u64,
        },
        ActionCancelled = "action_cancelled" {
            actor: i64,
            action_id: u64,
        },
        CancelRequested = "cancel_requested" {
            actor: i64,
        },
        AccessoryUsed = "accessory_used" {
            actor: i64,
            item: String,
            tier: i32,
        },
        ResolveRangeCheck = "resolve_range_check" {
            actor: i64,
            action_id: u64,
            target: Option<i64>,
            range: f64,
            message: String,
        },
        AbilitySetupFinished = "ability_setup_finished" {
            actor: i64,
            action_id: u64,
            key: String,
        },
        TravelArrival = "travel_arrival" {
            actor: i64,
            action_id: u64,
            key: String,
            expected_destination: Option<Point>,
            target: Option<i64>,
            range: f64,
            message: String,
        },
        ActionInterrupted = "action_interrupted" {
            actor: i64,
            action_id: u64,
            reason: String,
        },
        ActionUnlocked = "action_unlocked" {
            actor: i64,
            action_id: u64,
        },
        InspectRequested = "inspect_requested" {
            conn: Option<ConnId>,
            sequence: u16,
            actor: i64,
            target: i64,
        },
        TargetRequested = "target_requested" {
            conn: Option<ConnId>,
            sequence: u16,
            actor: i64,
            target: i64,
            action_id: Option<u64>,
        },
        DamageRequested = "damage_requested" {
            source: i64,
            target: i64,
            spec: DamageSpec,
        },
        MonsterIncomingTarget = "monster_incoming_target" {
            actor: i64,
            action_id: u64,
            ability_key: String,
            tier: i32,
            slot: u8,
            target: i64,
            shares: i32,
        },
        DisruptConsumeRequested = "disrupt_consume_requested" {
            actor: i64,
        },
        ClearSelectionRequested = "clear_selection_requested" {
            actor: i64,
        },
        DamageApplied = "damage_applied" {
            source: i64,
            target: i64,
            amount: i32,
            absorbed: i32,
            hp_before: i32,
            hp_after: i32,
            origin: DamageOrigin,
            dot_source: bool,
        },
        HealRequested = "heal_requested" {
            source: i64,
            target: i64,
            amount: i32,
            origin: DamageOrigin,
        },
        HealApplied = "heal_applied" {
            source: i64,
            target: i64,
            amount: i32,
            hp_before: i32,
            hp_after: i32,
            origin: DamageOrigin,
        },
        Defeated = "defeated" {
            actor: i64,
            killer: Option<i64>,
            from_effect: bool,
        },
        EffectApplyRequested = "effect_apply_requested" {
            apply: EffectApply,
        },
        EffectRemoved = "effect_removed" {
            target: i64,
            instance: EffectId,
            reason: EffectRemoval,
        },
        ShatterShieldsRequested = "shatter_shields_requested" {
            target: i64,
            percent: i32,
        },
        EffectTickDue = "effect_tick_due" {
            target: i64,
            instance: EffectId,
            monster: bool,
        },
        EffectExpireDue = "effect_expire_due" {
            target: i64,
            instance: EffectId,
            monster: bool,
        },
        AutoAttackDue = "auto_attack_due" {
            actor: i64,
            target: i64,
            generation: u64,
        },
        MonsterThinkDue = "monster_think_due" {
            actor: i64,
            target: Option<i64>,
        },
        MonsterDecideDue = "monster_decide_due" {
            actor: i64,
        },
        MonsterUpdateDue = "monster_update_due" {
            actor: i64,
        },
        MonsterHeartbeatDue = "monster_heartbeat_due" {
            actor: i64,
        },
        MonsterRegenDue = "monster_regen_due" {
            actor: i64,
        },
        MonsterAggro = "monster_aggro" {
            actor: i64,
            source: i64,
        },
        MonsterSpawn = "monster_spawn" {
            actor: i64,
            species: String,
            region: String,
            point: Point,
            aggro: f64,
            leash: f64,
            wander: f64,
            arena_match: Option<i64>,
        },
        MonsterPopulationDue = "monster_population_due" {
            region: String,
        },
        MonsterSummonBrood = "monster_summon_brood" {},
        MonsterRemove = "monster_remove" {
            actor: i64,
        },
        MonsterMoveDue = "monster_move_due" {
            actor: i64,
        },
        MonsterRetaliate = "monster_retaliate" {
            actor: i64,
            source: i64,
        },
        MonsterWindupCleared = "monster_windup_cleared" {
            source: i64,
            target: i64,
            key: String,
            winding: bool,
        },
        KnockbackRequested = "knockback_requested" {
            actor: i64,
            origin: Point,
            tiles: i32,
        },
        RaidTick = "raid_tick" {},
        RaidRecordAttacker = "raid_record_attacker" {
            source: i64,
            target: i64,
        },
        EquipmentChanged = "equipment_changed" {
            actor: i64,
        },
        CooldownResetRequested = "cooldown_reset_requested" {
            actor: i64,
            except_slot: Option<u8>,
        },
        HeroSync = "hero_sync" {
            actor: i64,
        },
        HeroRemoved = "hero_removed" {
            actor: i64,
        },
        LeaveBattleRequested = "leave_battle_requested" {
            actor: i64,
        },
        HeroUpdateDue = "hero_update_due" {
            actor: i64,
        },
        ActorMoved = "actor_moved" {
            actor: i64,
        },
    }
}
