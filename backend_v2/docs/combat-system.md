# Combat system design

## Goal

The rewrite must keep the behavior the MMO3D client and the Java server expect, and it must organize combat the way the MMO server does.

The message semantics, SQLite schema, saved JSON, tick clock, and validation messages stay the same. Message payloads use fixed binary layouts on both sides. The internal code changes.

`battle.rs` becomes a thin state and service facade. It must not name an item, an ability, or an effect. Behavior for one item lives in that item's active ability files or its passive effect files. Behavior for one effect lives in that effect's file. Generic combat code handles timing, validation, targeting, range, damage, healing, shields, stats, effects, combat modes, and frames.

The behavior source is `/home/vake/Projects/MMO3D/server`. The organization source is `/home/vake/Projects/MMO`. Neither source is edited by the rewrite.

## What is wrong now

`battle.rs` mixes four kinds of code in one place.

- Generic combat rules such as range, defense, shields, death, and frame output.
- Per-item behavior in `weapon_power`, `after_hit`, `self_skill`, and `weapon_passive`.
- Per-effect behavior in `apply`, `effects`, and the stat methods.
- Monster AI and boss state in `turn_mob`.

The hardcoded lists make this worse. `SHIELDS`, `SOFT_DEBUFFS`, `per_source`, and `period` decide behavior by name. `apply` checks the black dragon species and the `interrupt_guard` effect by name. `weapon_power` contains the trident, long spear, lunge, and impale gap rules. `after_hit` contains one branch for each of eleven ability keys. `self_skill` contains a branch for each armor skill. `weapon_passive` knows the sunward, veilstitch, verdant, and nullstone amulets.

A new item currently needs edits in several places. The core grows with every item, and a reader has to search the whole file to understand one item.

The effect system also scans every active effect each turn. The MMO server schedules effect ticks and expiry events instead.

## Terms

An actor is a hero or a monster.

An ability is an active action from an item, a monster, or an auto attack. An ability has a catalog definition and one behavior file per tier.

An effect is a timed or carried state. A passive item effect is an effect that stays active while the item is equipped.

A trigger is a point where a passive effect can react. Examples are before a weapon skill, after a hit, after a kill, and on equip.

An encounter holds regional combat state. Duels, PvP rules, monster populations, arena settlement, and pending invitations live here.

## The four owners

Combat code has four owners.

State is plain data. `Combatant`, `EffectInstance`, `ActionState`, `Encounter`, and `MonsterMemory` hold values. They do not calculate damage or look up item keys.

Generic operations work for every actor and every content id. Validation, action timing, effect lifecycle, damage and healing, stats, geometry, modes, monster turn scheduling, persistence, and frames live here.

Plugins hold behavior for one ability or one effect. An ability plugin knows what guard cut does. An effect plugin knows what bleed does on tick. The generic core does not call either by key. Plugin registries hold static references, so `Sim` stays `Send` and no `Rc` or `RefCell` enters the combat state.

Events carry every trigger point and every state change request. Some trigger points invoke passive hooks from inside the event that owns the moment, so the returned events keep their order. A plugin never receives `&mut Sim`, a database handle, or a network session. It returns events, and the event handler applies them.

## Folder layout

The combat domain becomes one package under `src/game/combat`. The old `models/combat.rs` and `services/battle.rs` move into it. `battle.rs` can remain as a small facade while callers move, then disappear if nothing needs it.

```text
backend_v2/src/
  game/
    combat/
      mod.rs
      state/
        mod.rs
        actor.rs
        encounter.rs
        effect.rs
        action.rs
        monster.rs
      core/
        mod.rs
        context.rs
        validation.rs
        actions.rs
        effects.rs
        damage.rs
        stats.rs
        time.rs
        geometry.rs
        modes.rs
        monster_turns.rs
        frames.rs
        persistence.rs
      abilities/
        mod.rs
        guard_cut/
          mod.rs
          t1.rs
          t2.rs
          t3.rs
          t4.rs
          t5.rs
          t6.rs
        auto_attack_longsword/
          mod.rs
          t1.rs
          t2.rs
          t3.rs
          t4.rs
          t5.rs
          t6.rs
      effects/
        mod.rs
        guard_cut.rs
        bleed.rs
        sunward_amulet.rs
        ...
      monsters/
        mod.rs
        black_dragon.rs
        ...
  events/
    abilities.rs
    handlers/
      abilities/
        guard_cut_t1.rs
        ...
      combat/
        mod.rs
        use_gear_skill_requested.rs
        action_started.rs
        action_committed.rs
        action_resolved.rs
        action_interrupted.rs
        action_unlocked.rs
        target_requested.rs
        damage_requested.rs
        damage_applied.rs
        heal_requested.rs
        heal_applied.rs
        defeated.rs
        effect_apply_requested.rs
        effect_removed.rs
        effect_tick_due.rs
        effect_expire_due.rs
        auto_attack_due.rs
        monster_think_due.rs
        equipment_changed.rs
  ...
```

The existing top-level event categories stay. Per-tier ability events and their generated handler files stay. Effect files replace the effect-id branches in `battle.rs`. Monster files replace the species branches in `turn_mob`.

`game/combat` is the only home for new combat behavior. A reader who opens an ability or effect file sees all of its behavior in one place.

## Ability plugins

Every active tier keeps one event variant and one handler file. The handler does no combat math. It builds a read-only context and calls the tier plugin.

```rust
pub struct AbilityAction {
    pub action_id: u64,
    pub conn: Option<ConnId>,
    pub sequence: u16,
    pub actor: EntityId,
    pub region: String,
    pub slot: u8,
    pub target: Option<EntityId>,
    pub source: ActionSource,
    pub phase: AbilityPhase,
}

pub enum AbilityPhase {
    BeforeResolve,
    Resolve,
    AfterHit(HitReport),
    OnKill(HitReport),
    AfterUse,
}

pub trait AbilityBehavior: Sync {
    fn validate(&self, _view: &AbilityView<'_>) -> Result<(), String> {
        Ok(())
    }

    fn before_resolve(&self, _ctx: &AbilityCtx<'_>) -> Result<Vec<Event>, String> {
        Ok(Vec::new())
    }

    fn resolve(&self, ctx: &AbilityCtx<'_>) -> Vec<Event>;

    fn after_hit(&self, _ctx: &AbilityCtx<'_>, _hit: &HitReport) -> Vec<Event> {
        Vec::new()
    }

    fn on_kill(&self, _ctx: &AbilityCtx<'_>, _hit: &HitReport) -> Vec<Event> {
        Vec::new()
    }

    fn after_use(&self, _ctx: &AbilityCtx<'_>) -> Vec<Event> {
        Vec::new()
    }
}
```

`AbilityCtx` is read-only. It exposes stats, effects, target state, range, line of sight, equipment, timing, and action context. It returns event builders such as `damage`, `heal`, `apply_effect`, `remove_effect`, `schedule`, `move`, and `present`. A plugin decides what happens. The event handler applies it.

`BeforeResolve` runs the ability's pre-resolve setup and the item passives that must happen before the ability calculation. The handler calls the ability's `before_resolve` hook first, then the generic passive-trigger helper, returns those events first, and then emits the `Resolve` event. If the setup fails, the handler cancels the action and skips both the passives and the resolve. This keeps the current amulet order. Sunward amulet healing and veilstitch buffs still apply before the weapon skill resolves.

`Resolve` runs the ability. It emits damage, healing, effect, movement, and presentation requests.

`AfterHit` runs once per target after the final damage request for that target when the target survives. It carries the original `action_id`, ability key, target, hit index, total hits, damage, target HP before and after the hit, and the target HP fraction before the first hit. This hook holds behavior such as guard cut, flurry, reaping edge, and harvest. It uses the original action context and does not read the actor's displayed cast state, because that state clears at resolve.

`OnKill` runs when the target dies from this action. It exists for future items. Current MMO3D logic has no ability branch that needs it, but the MMO content does have kill-triggered behavior.

`AfterUse` runs in the cleanup phase. It holds post-action work such as disruption consumption and item passives that react to a completed skill.

A family folder has a shared module for rules used by every tier. A tier file calls the shared rule, overrides one hook, or implements the full behavior.

```rust
pub struct GuardCutT3;

impl AbilityBehavior for GuardCutT3 {
    fn resolve(&self, ctx: &AbilityCtx<'_>) -> Vec<Event> {
        vec![ctx.damage(DamageSpec::attack(20, 1.0, 0.0).from_action(ctx))]
    }

    fn after_hit(&self, ctx: &AbilityCtx<'_>, _hit: &HitReport) -> Vec<Event> {
        vec![ctx.apply_effect("guard_cut", 1)]
    }
}
```

The example has no item key check. The core does not know what guard cut is. The file does.

## Effect plugins

Effects use generic lifecycle events. The event names are the same for every effect. The effect file owns behavior.

```rust
pub trait EffectBehavior: Sync {
    fn on_apply(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &mut EffectInstance,
    ) -> Vec<Event> {
        Vec::new()
    }

    fn on_tick(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &mut EffectInstance,
    ) -> Vec<Event> {
        Vec::new()
    }

    fn on_expire(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &mut EffectInstance,
    ) -> Vec<Event> {
        Vec::new()
    }

    fn on_consume(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &mut EffectInstance,
    ) -> Vec<Event> {
        Vec::new()
    }

    fn on_remove(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &EffectInstance,
    ) -> Vec<Event> {
        Vec::new()
    }

    fn stack_policy(&self) -> StackPolicy {
        StackPolicy::FromDefinition
    }

    fn blocks_interrupt(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &EffectInstance,
    ) -> bool {
        false
    }

    fn modify_stats(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &EffectInstance,
        _out: &mut StatSheet,
    ) {
    }

    fn modify_effect(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &EffectInstance,
        _incoming: &mut EffectApply,
    ) -> (EffectDecision, Vec<Event>) {
        (EffectDecision::Allow, Vec::new())
    }

    fn modify_damage(
        &self,
        _ctx: &DamageCtx<'_>,
        _effect: &mut EffectInstance,
        _damage: &mut DamageSpec,
    ) -> Vec<Event> {
        Vec::new()
    }

    fn on_trigger(
        &self,
        _ctx: &EffectCtx<'_>,
        _effect: &mut EffectInstance,
        _trigger: &Trigger,
    ) -> Vec<Event> {
        Vec::new()
    }
}
```

The `Trigger` value names the moment. The core values are `Attack`, `WeaponSkill`, `AttackOrSkill`, `SkillCast`, `Hit`, `Kill`, `HitTaken`, `Rest`, `Run`, `CombatStart`, and `Equip`. The hit, kill, and hit-taken values carry the `HitReport`. The skill values carry the ability key and slot. The effect file reads the fields it needs.

Most files implement one or two hooks.

`on_remove` runs for every removal path, including purge, replacement, and carrier unequip. `on_expire` runs only for natural expiry.

The effect definition states a consume trigger. The core calls `on_consume` at the matching moment, decrements a stack, and removes the effect when the count reaches zero. The trigger values are `None`, `OnTick`, `OnAttack`, `OnWeaponSkill`, `OnAttackOrSkill`, `OnHitTaken`, and `OnSkillCast`.

`GuardCut` uses the per-source scope and implements `modify_stats` to add a flat defense modifier per stack.

`Bleed` implements `on_tick` and returns a damage request with the current stack count. The core schedules the next tick.

`IronWillGuard` implements `modify_effect` and halves the duration of an incoming control effect. It can also return an event that consumes itself.

`InterruptGuard` implements `modify_effect` to veto control effects and `blocks_interrupt` to stop the action interruption path.

`BulwarkShield` implements `on_expire` and reads the absorbed amount to heal the owner.

`SunwardAmulet` implements `on_trigger` for a weapon skill and returns a heal based on magic and tier.

The generic layer handles duration, refresh, stack limits, tick scheduling, expiry, removal, visibility, shield absorption, and containment. An effect file handles values and special behavior. No effect needs a `match` arm in `battle.rs`.

Control effects carry a `control` tag. A `stun` tag also requests an interruption. The generic handler stops movement and queues the interruption when the effect lands, before it inserts the effect. The target's `blocks_interrupt` effects stop the interruption. The effect file owns the duration, the amount, and any special rule.

The effect handler runs every target `modify_effect` hook before it applies an incoming effect. If any hook's decision is `EffectDecision::Veto`, the handler applies no effect and drops events from the other hooks. Otherwise it applies the effect and returns their events.

## Effect identity and stacking

One actor has one effect container. The container preserves application order. That order is visible to purge and to frame output.

An effect instance holds its instance id, effect id, source, target, tier, stacks, applied tick, expiry tick, next tick, absorbed amount, order, tags, values, hidden flag, and carrier flag.

Stacking has a scope and a policy. The scope replaces `per_source` and the separate `disruption` map.

- `PerTarget` gives one instance for an effect id on a target. The timed block and interrupt guard effects use this.
- `PerSource` gives one instance for an effect id and source pair on a target. Bleed, burn, poison, curse, guard cut, and the other per-source effects use this.
- `Independent` gives every application its own instance. Shields that can overlap use this.

The policy is a plugin hook. The policy values are `RefreshDuration`, `AddStack`, and `IgnoreIfPresent`. The effect plugin returns the policy, the stack cap, the timing, and the consume trigger. The apply request can override the duration. The hide flag controls whether the frame shows the instance.

The MMO `INDEPENDENT_INSTANCES` policy becomes the `Independent` scope.

The old `per_source` function goes away. An effect plugin states its scope and cap.

The old `SOFT_DEBUFFS` list goes away. Cleanse and purge use effect tags and container order. `purge_one` removes the first matching instance by order.

The old `SHIELDS` list goes away. A shield is an effect with an absorb value. The damage pipeline reads that value, reduces it, emits the effect update, and removes the effect when the absorb reaches zero.

`life_decay` becomes a max HP modifier in an effect file. The effect container recalculates the maximum when an effect with a max HP modifier is added, changed, or removed. The current formula keeps its percent phase and floor.

`disruption` becomes a hidden per-source effect with a `disrupt` tag. The after-use hook consumes one stack. The magic calculation asks the stat resolver for the final disruption value.

## Events and scheduling

Handlers return events. A delayed action returns one internal wrapper.

```rust
Event::Scheduled {
    at: u64,
    phase: Phase,
    event: Box<Event>,
}
```

The engine inserts the inner event at `at`, records its phase, and never dispatches the wrapper. Metrics report the inner event. The current queue already has `push_at`; the scheduler needs a phase-aware insert and a handler return path. Immediate follow-ups keep using `push_child` and due tick 0. The engine appends returned events in the order the handler returns them.

Every scheduled event stores an absolute server tick. Plugins use time helpers to convert milliseconds, speed, and cooldown reduction. They do not do their own tick math. An event scheduled for the current tick cannot use an earlier phase than the event that schedules it. The scheduler clamps a current or past due tick to the current tick and raises the phase to at least the current phase. A future tick keeps its requested phase.

The queue sorts by due tick, phase, and insertion order. Immediate events keep the Java rule. A follow-up with due tick 0 runs before any scheduled event, including events due at the current tick. Phases order scheduled events that share a due tick. Four phases control one tick.

1. `Simulation` runs input, movement, combat actions, damage, healing, effects, and triggers.
2. `Cleanup` runs ability after-use hooks, disruption consumption, and post-action item passives.
3. `Unlock` finishes the action. Monsters can then schedule their next decision.
4. `Presentation` builds frames and snapshots.

Gameplay inside a phase uses FIFO insertion order. Immediate events also use FIFO insertion order. The later phases exist so after-hit chains finish before the action is unlocked and before the client sees the frame. They also let the game keep the current MMO3D order while follow-ups stay immediate events.

A handler that claims an actor, an item, or a target stores the claim before it returns. Other immediate events can run before its follow-ups, so a later input must see the claim.

A frame for tick T runs after every simulation, cleanup, and unlock event due at T, including events scheduled during T. No frame builder reads half-finished action state.

The action phases map directly to the current cast code and to the MMO event tree.

| MMO concept | Rust event |
| --- | --- |
| Skill cast start | `ActionStarted` |
| Cast commit | `ActionCommitted` |
| Action resolve tick | `ActionResolved` |
| Cast interruption | `ActionInterrupted` |
| Action unlock | `ActionUnlocked` |
| Skill execution | per-tier `AbilityEvent` with `Resolve` |
| Delayed auto attack | `AutoAttackDue` and the basic tier event |
| Monster decision tick | `MonsterThinkDue` |
| Target request | `TargetRequested` |
| Apply effect request | `EffectApplyRequested` |
| Remove effect request | `EffectRemoved` |
| Equipment change | `EquipmentChanged` |
| Damage request | `DamageRequested` |
| Applied damage | `DamageApplied` |
| Heal request | `HealRequested` |
| Heal applied | `HealApplied` |
| Actor defeat | `Defeated` |
| Effect tick due | `EffectTickDue` |
| Effect expiry due | `EffectExpireDue` |
| Monster attack or skill | monster action request and per-tier `AbilityEvent` |
| Apply damage to entity | `DamageRequested` plus shields and mitigation |
| After survived behavior | per-tier `AbilityEvent` with `AfterHit` |
| Knockback | movement request |

## Action lifecycle

A client skill request enters as `CombatEvent::UseGearSkillRequested`. The session handler decodes it and puts it on the queue.

The combat command handler resolves the item in the slot, reads its ability key, and runs the frozen validation order. The order covers alive, controlled, forced movement, silence, action in progress, GCD, item cooldown, basic next attack, rooted movement abilities, target inspection, target changed, range, line of sight, equipment lock, duel and PvP rules, and monster immunity. Ability-specific validation calls the tier plugin's `validate` hook.

A failed validation sets the same message and `session.rejected` flag as the Java server. It does not start an action.

A successful validation sets the action state and returns `ActionStarted`. The action records its slot, ability key, target, start tick, windup end, execution end, and a new `action_id`. The command handler schedules `ActionCommitted` at the windup end and `ActionResolved` at the end of windup plus execution before it returns. The lock and timers are set before it returns, so a queued input cannot start another action and a failed notification cannot strand it. The `ActionStarted` handler stops movement, clears stealth, and sets the basic next attack timer when the action is a basic attack.

`ActionCommitted` applies the gear item cooldown and the global cooldown. A basic attack has no item cooldown. It marks the action committed. An interruption during windup applies the interruption cooldown, clears the action, and cancels the pending commit and resolve. An interruption at or after execution start commits the normal cooldown if the commit event has not run, clears the action, and cancels the resolve. A `blocks_interrupt` effect stops this path before it cancels anything.

The action module schedules `ActionResolved` for the resolve tick. At that event the action enters its resolving state. The resolve checkpoint checks that the action, target, and range are still valid. A failure cancels the action, schedules `ActionUnlocked`, and skips the remaining resolve work. A pass schedules the per-tier event with phase `BeforeResolve`, an after-use event in cleanup, and `ActionUnlocked` in unlock.

The `BeforeResolve` handler runs the ability's pre-resolve setup first, then pre-action item passives. It returns their events and then the `Resolve` event. If the setup fails, it sets the message, cancels the action, schedules `ActionUnlocked`, and skips the passives and the resolve. This order keeps dash and charge checks before the passives. A successful dash finishes before the sunward amulet heal and veilstitch buff, which still apply before the weapon skill.

The `Resolve` handler calls the tier plugin. The plugin returns damage, healing, effect, movement, and presentation requests. The handler lowers the displayed cast state here, as the current code does before `strike_hero`.

A damage request carries its origin.

```rust
pub enum DamageOrigin {
    Ability {
        action_id: u64,
        key: AbilityKey,
        hit: u8,
    },
    Effect {
        instance: u64,
    },
    Passive,
    Environment,
}
```

After a damage request, the pipeline emits `DamageApplied`. The final request for an ability target also emits the same tier event with `AfterHit` when the target survived. A killing request emits `OnKill` to the source and the remaining requests for that target are ignored. A bonus request such as the stormglass bonus takes over the final flag, so the ability gets one `AfterHit` after the bonus and no second event. If the origin is an effect, the effect's own hook decides the follow-up.

The damage pipeline runs item passives that react to this hit before it queues the ability's `AfterHit` event. Stormglass amulet bonus damage still applies before guard cut. The passive acts on the last hit and returns the bonus request, which becomes the final request. This is why hit-triggered passives are invoked by the damage handler instead of through a separate trigger event. A separate trigger event would delay the passive results until after the ability follow-up and change the numbers.

The actor stays in the resolving state until the unlock phase. A second action request during the after-hit chain sees the action-in-progress gate. The cast frame is already clear because the displayed cast state is separate from the action lock.

The cleanup phase runs the ability's `AfterUse` hook, disruption consumption, and item passives that react to a completed skill. The handler returns their events as immediate follow-ups, so any work they schedule for the current tick finishes before the unlock phase.

The `ActionUnlocked` handler releases the action, restoring any suspended windup. Only monsters schedule another decision automatically. Presentation runs after unlock.

Late events carry `action_id`. The handler ignores a resolve, commit, or follow-up whose id no longer matches the current action. The unlock phase keeps the action active through its immediate follow-ups, so this check rejects only events that survive past their action. A stale event cannot consume a cooldown, interrupt a new action, or apply damage from an old cast.

## Player attacks and movement

A basic attack requires an explicit attack command. Inspecting, targeting with Tab, accepting a duel, finishing an ability and receiving damage leave the player free to choose the next action. A duel still selects the opponent and grants the three-second countdown. Monsters keep their independent attack and chase behavior.

The command and snapshot formats are unchanged. The Rust event names `AutoAttackDue` and `ActionSource::AutoAttack` still identify a basic attack internally. Each accepted `TargetRequested` authorizes one swing. The server can retry the approach to get into range, but a successful swing ends that request. Clicks during the basic or global cooldown do not queue future swings. The same target can be attacked again after cooldown. Clearing or failing a pending gear skill no longer schedules a basic attack.

An accepted manual move increments the target generation so a delayed approach cannot pull the hero back to the enemy. Movement before commitment still cancels the windup. At or after commitment, movement starts immediately and the action retains its normal cooldown, resolve time, target and range checks. Moving out of resolve range can cost the hit. Death, roots, forced movement priority and invalid destinations still block movement. The previous rule discarded movement input during execution, including the entire 350 ms execution of Guard Cut T1.

### Client presentation and verification

The client holds the predicted basic swing for one combat step after an early command acknowledgement. A matching cast continues the same animation. Movement releases the attack pose without altering the server action. The camera eases small changes in direction independently of input, and snaps across large position changes. Walk playback uses horizontal travel per second divided by the two-step distance of 1.9104 m, scaled by the actual clip duration. Turning uses the same relative pace. Local preview starts at 4 m/s and learns from consecutive server playback samples. The server speed setting itself is unchanged.

The Compatibility renderer prepares common attack, trail, target, route, loot and stealth materials at scene setup. Monsters keep their original materials throughout the death pose. The combat clock still governs online corpse removal. The timings below were recorded with an intermediate shared fade shader before the fade was removed.

Vanish leaves a short cloud where the skill resolves. The owner and current party members see the translucent character and equipment while the stealth buff is active. Weapon glow geometry is hidden during the buff. Other viewers lose both the actor and its minimap marker. The client checks party membership on each playback step. Game settings → Effects above health bars controls the overhead timers and stack counts independently of the fixed HUD. Monster IDs and player IDs are resolved separately from existing combat snapshots.

A local test used Godot 4.7.2, Intel Arc B390 OpenGL, a 1152 × 648 window capped at 60 FPS and a temporary Rust database with three bees in First City. Frame intervals were sampled at each render. The table shows the longest interval overlapping each death from 150 ms before the event through 350 ms after it. Each row represents one run. These figures measure client stalls and exclude scene unloading.

| Shader cache | Death 1 | Death 2 | Death 3 |
| --- | ---: | ---: | ---: |
| Fresh, before | 1,118 ms | 91 ms | 127 ms |
| Fresh, after | 33 ms | 24 ms | 30 ms |
| Warm, before | 82 ms | 95 ms | 124 ms |
| Warm, after | 29 ms | 23 ms | 27 ms |

The temporary GPU profiler also measured the interval between pre-draw and post-draw. Disabling loot alone left roughly 80 ms stalls at each death. Removing the material change eliminated those recurring spikes. Fresh shader compilation can still add loading time. Other maps, GPUs and boss-specific effects can have different costs.

In the two-player duel test, movement first appeared at the next physics sample (about 17 ms at 60 Hz) both on loopback and through the delay relay. Both players observed the same final position. This is the time to local movement, excluding input-device and display latency. The relay used 55 ± 15 ms and 110 ± 30 ms per direction for the two connections with simulated 110 ms retransmission stalls. A separate build with `PLAYER_SPEED` changed from 4 to 7 completed a 5 m walk on both clients. Integrating the animation rate over the walk gave 5 m of stride distance on each. This checks cadence. Foot contact on individual slopes still needs visual review.

The camera and player controllers both contribute to the navigation cache stamps. Re-exporting all nine regions produced byte-identical navigation files. Only their source stamps changed.

For regression testing, use a disposable Rust server and the Godot scripts in `tests/`. Run `test_basic_attack_spam.gd` with `-- --online --region=town --temporary-bag --server=127.0.0.1:PORT` to check a duel, a dodge during the first swing, observer convergence, idle time and repeated cooldown presses. Run `test_network_movement.gd` with the same options plus `--redirects` for repeated movement changes. The relay in `tests/latency_link.py` adds delay, jitter and ordered retransmission stalls. `test_local_motion.gd` covers multiple speeds without a server.

## Effect scheduling

Effect ticks also use scheduled events. Applying an effect schedules `EffectTickDue` at the next tick and `EffectExpireDue` at expiry. The tick handler calls the effect plugin, then schedules the next tick. The expire handler removes the instance if it is still present. A removed instance makes its scheduled events stale through the instance id.

The current `tick.combat_start`, `tick.combat_hero`, `tick.combat_mobs`, and `tick.combat_frames` stages go away. The tick event keeps session and movement work. Combat work and frames come from scheduled events and the presentation phase.

## Stats

Hardcoded stats move into a resolver. It starts from the actor's base values and applies ordered modifiers.

```rust
pub struct StatModifier {
    pub stat: Stat,
    pub phase: StatPhase,
    pub value: i32,
    pub source: ModifierSource,
}
```

`StatPhase` has base, flat, percent, final, and clamp stages. Within one phase, modifiers apply in source order. Effects expose modifiers from `modify_stats`. Gear stats and level effects use the same path.

The current order is part of the compatibility contract.

Attack power applies the base percentage, then flat effects such as revenge stack and confident shot, then the final focus percentage.

Defense starts from base and armor, applies flat cuts such as guard cut and shattered defense, applies percentage cuts, clamps at zero, and then applies iron will.

Magic starts from base, applies focus, subtracts disruption, and clamps at zero.

Combat speed starts at 100, adds flow, trained shot, hunter's speed, the veilstitch necklace effect, and the other modifiers, and clamps at 10.

Cooldown time uses the cooldown reduction percentage, rattled, and cooldown focus with the current rounding and floor.

Ability files call the stats helper. They do not call the hero attack power method or read a worn item to calculate a number. An effect file contributes the modifier and states its phase.

A max HP modifier follows the same path. The resolver computes the maximum from the original value and the active modifiers. The container calls the resolver when a max HP effect changes.

## Damage and healing

The damage pipeline is generic. An ability file builds a `DamageSpec`. The spec holds the base amount, attack and skill multipliers, damage type, tags, hit index, total hits, origin, lifesteal, mitigation mode, and flags such as final request, single target, area hit, or shared hit.

The mitigation mode names what the spec skips. `Normal` runs every step. `Piercing` skips shields and defense but keeps early cuts. `Direct` skips all mitigation. The long spear `lunge` uses piercing. The stormglass amulet bonus uses direct.

The current MMO3D order is part of the compatibility contract. Hero damage runs an early cut such as timed_block, then shields in effect order, then armor, then hit-taken triggers. Monster damage runs defense and then HP because monsters have no shield effects. The generic pipeline keeps one order and lets any actor carry a shield.

The pipeline runs these stages.

1. Apply outgoing effect modifiers and consume effects that carry a consume trigger.
2. Apply early incoming cuts such as timed_block.
3. Apply shields in effect order and record the absorbed amount.
4. Apply the target's defense or magic formula for the damage type.
5. Run the target's hit-taken triggers with the pre-hit HP and the final loss.
6. Remove HP, emit `DamageApplied`, and handle death.
7. If the target survived, run source-side hit-triggered passives and queue the ability's `AfterHit` on the final request. If the target died, run on-kill triggers and queue `OnKill`.

The source-side passives include stormglass amulet bonus damage. They run before the ability's `AfterHit`. The passive acts on the last hit and can turn its bonus request into the final request. The target's hit-taken triggers include `revenge_stack`. They run before HP removal.

The ability file supplies the formula pieces that belong to that item. The long spear gap bonus lives in the long spear ability file. The trident height bonus lives in the trident ability file. Guard cut's defense cut lives in the guard cut effect. The core owns defense, armor, shields, death, and shared damage.

Shared damage is a flag and a group on the damage spec. The monster or effect file supplies the group and the split. The source-side stages and the formula run once before the split. The pipeline then emits one damage request for each recipient. Each recipient runs stages 2 through 7.

Healing is a request with an amount and tags. The target's healing modifiers and current maximum apply. Overheal is clipped at maximum HP. The handler emits `HealApplied` and the heal presentation.

Death is generic. The pipeline sets HP to zero, emits the death presentation, ends the actor's action, clears its target, and emits `Defeated`. The `Defeated` handler clears targets and cancels actions that point at the dead actor. Loot, revive, and duel settlement are mode and monster handlers. An ability file does not decide what happens to a dead target beyond its own `OnKill` behavior.

## Geometry and modes

Geometry stays in the combat core and the movement service.

The core has 3D distance including height, target radius checks, line-of-sight checks, world clearance, gap calculation, and dash and knockback endpoints. Ability files ask for a range check or a gap value. They do not calculate distance from raw points.

The current trident, long spear, lunge, and impale gap scaling moves into their ability family files. The geometry helper returns the distance and height gap. The family file turns that into a damage multiplier.

Dash and knockback produce movement requests. The movement service applies collision and updates position. The combat core never writes a position directly.

Duel, PvP, party, safe-zone, arena, and monster hostility rules live in `core/modes.rs`. Ability and effect files cannot bypass those rules. A damage request does not decide whether the target is hostile. The mode handler checks the target before the action starts and again when damage applies.

## Item passives

An item passive is a carrier effect. The item catalog maps each item tier to its active ability keys and its carrier effect ids.

Equipping an item adds its carrier effects to the owner's effect container. Unequipping removes them. The inventory handler emits `CombatEvent::EquipmentChanged`. The effect handler syncs the carriers and calls the install and remove hooks. The combat state stays valid when equipment changes through admin commands, loot, or a normal equip action.

A carrier effect has no duration and no tick. It can have stat modifiers, trigger hooks, and damage modifiers. It is hidden from the client unless the client should see it.

The old `weapon_passive`, `neck`, `ring`, and `necklace_speed` checks go away. The sunward amulet heal is a carrier effect that reacts before a weapon skill. The veilstitch buff is a carrier effect with an on-skill hook. The nullstone amulet purge is a carrier effect that emits a purge request. The ring regeneration is a carrier effect that reacts to a rest tick. The stormglass bonus is a carrier effect that reacts to the last basic hit and returns a direct bonus damage request that takes over the final flag.

Carrier sync runs after the equipment is updated. The passive effect files never read the inventory. They read the effect instance and the context.

## Monster AI

The generic monster code handles scheduling and action lifecycle. A species file handles decisions.

`MonsterDecideDue` handles pursuit every 30 ticks. Initial aggro determines when a monster notices a hero. Once engaged, it follows a valid target up to twice its configured leash from home. If a route fails, it retries for 210 ticks (2.1 seconds) before disengaging. A successful route or return to attack distance clears the retry deadline. Death, region changes, forbidden areas and leash violations still trigger normal target replacement or reset.

Damage or any effect from a hostile hero, including a resisted one, makes an idle monster target that hero. A monster that already has a target keeps it.

`MonsterThinkDue` selects attacks on the five-tick combat cadence. Selection, attack start and direct impact all measure distance using live positions and the monster’s body radius. Line of sight uses navigation anchors because a monster can stop between grid nodes. A missed impact leaves pursuit active. If disengaging cancels a windup, the server schedules a new turn because the canceled action will never unlock.

A monster has a `MonsterMemory` value for species state. The base `Mob` model has HP, defense, reach, attack interval, target, and position. Timers for the black dragon ward, seal, prison, collector debt, enrage phase, and similar mechanics live in the typed memory enum. The species file reads and writes its own variant.

The species file chooses the next action. It returns a monster attack or skill request. The generic action lifecycle handles windup, commit, range, and resolve. Monster abilities use the same per-tier ability events and ability files as player items. A monster attack is an ability with `ActionSource::Monster`.

Area attacks and novas are ability requests with an area spec. The generic handler collects targets by geometry and emits one damage request per target. The species file supplies the radius and filters. Shared damage uses the damage group. Wards, seals, prisons, enrage, regeneration, and intermissions are carrier effects or species hooks, not checks in the generic damage pipeline.

The current `turn_mob` body splits into three parts.

- Ward, seal, and prison timers become species hooks and scheduled due events.
- Effect ticks become effect due events.
- Target choice, stun, nova, windup, attack interval, and healing become the monster action lifecycle and the species file.

No species name reaches the generic core. The generated monster registry maps a species id to its AI file.

The effect handler asks the target's species immunity set before it applies an effect. The black dragon immunity to stun, silence, and root is data, not a species branch.

## Frames and presentation

The client stays untouched. Frame shapes and field order stay exactly as they are.

`Status` order is hp, max, target, name, effects, cast, windup, hostile.

`EffectView` order is count, tier, source, absorbed, end, next.

`Windup` carries key, victim, start, end, reach, and yaw.

`Frame` order is tick, resources, heroes, monuments, monsters, events, cooldowns, gcd, message, opponent, invited, duel, opponentName, pvp, inspected, engagement, foes. During a duel the frame ends with duelArea: center x, y, z and radius in millimetres, then the leave ticks of the viewer and the rival.

Plugins never build packets and never write to a session. They emit typed presentation records. The frame builder filters hidden effects, collects windup and cast state, orders the records, and writes the frozen binary layout. Animation ids and colors come from the combat catalog or from a named constant in the effect file. The helper that writes the current `event` entries keeps its field order and deduplication rules.

The frame builder keeps the current viewer rules. Per-source effects collapse into one view per effect id, with the highest tier, the latest end tick, the total count, and the current source value. The aggregate leaves source at zero unless a same-key single-source effect supplies it. A `disrupt`-tagged effect is shown to the target's owner as an aggregate, to the arena, and to its source. A `ward`-tagged monster effect is shown with its owner, end tick, and remaining seals. Hidden effects stay out of the frame.

## Data and code generation

The runtime reads a typed combat catalog. It does not read `/home/vake/Projects/MMO` at runtime.

The port tool reads the MMO YAML, MMO3D equipment data, and the private monster files under `backend_v2/data` during development. It writes normalized JSON into `data/combat` and adds passive effect ids to `equipment.json`.

```text
data/
  equipment.json
  combat/
    abilities.json
    effects.json
    monsters.json
```

`abilities.json` holds active ability definitions, including the current fields, the ability type, and the MMO application animation metadata for skills. The current effect-like entries in `data/abilities.json` move to `effects.json` and do not become ability events.

`effects.json` holds effect metadata, name, description, target mode, tags, icon, animation, hidden flag, carrier flag, and the display `values` the client reads. Runtime duration, tick interval, stack scope, stack policy, cap, consume trigger, damage, and healing come from the effect plugin in `src/game/combat/effects`. The JSON file is not authoritative for behavior. Current MMO3D ticks most effects every 100 ms, the curse dot every 300 ms, and the run ramp every 50 ms.

Effects that exist only in MMO3D, such as `blood_contract`, `sun_seal`, and `bone_prison`, get catalog entries and effect files from the MMO3D definitions instead of the MMO YAML.

`equipment.json` stays the item source. The existing item catalog gains an optional passive effect list per item tier. The combat catalog reads that item data and does not keep a second item map. An admin item edit updates `equipment.json` and queues a catalog reload event for the simulation thread. The reload re-syncs carrier effects for actors wearing the changed items.

`monsters.json` holds species stats, abilities, immunities, and AI plugin id.

Event variants and handler files are generated from the active ability catalog. The generator never overwrites a hand-written plugin file. Effect stubs can be generated once, but an existing effect file is kept.

The only content-id dispatchers are generated. The event router maps an ability event to its tier file. The effect registry maps an effect id to its `EffectBehavior`. The monster registry maps a species id to its AI file. Those dispatchers contain no combat rules.

## Mapping from the current code

| Current owner | New owner |
| --- | --- |
| `apply`, `buff`, `debuff`, `purge_one`, `shielded` | `core/effects.rs` and effect files |
| `hit_mob`, `monster_damage`, `incoming`, `mitigate` | `core/damage.rs` and effect hooks |
| `effects` tick loop | `EffectTickDue`, `EffectExpireDue`, and effect files |
| `defense`, `attack_power`, `magic`, `speed`, `cooldown_ticks`, `adjusted` | `core/stats.rs`, `core/time.rs`, and effect modifiers |
| `weapon_power`, `after_hit`, `strike_actors`, `strike_hero`, `self_skill` | `abilities` family and tier files |
| `weapon_passive`, `neck`, `ring`, `necklace_speed` | carrier effect files and `equipment.json` |
| `turn_hero` action branches | `core/actions.rs` and auto attack due events |
| `interrupt_hero`, `cancel_hero`, `commit_hero` | `core/actions.rs` and effect hooks |
| `turn_mob` AI and boss checks | `core/monster_turns.rs` and `monsters` files |
| `knockback`, `dash` | `core/geometry.rs` and movement events |
| `select`, `inspect` | `TargetRequested` handler and mode rules |
| `challenge`, `answer` | duel request events and `core/modes.rs` |
| `duel_hit_heroes`, `hostile`, `settle_arena` | `core/modes.rs` |
| `visible_effects`, `frame` | `core/frames.rs` |
| `leave_battle`, revive timer, and rest recovery | mode handlers and generic state recovery |
| `Saved` persistence | `core/persistence.rs`, same fields |

The black dragon immunity to stun, silence, and root becomes species immunity data. The `interrupt_guard` effect becomes an effect hook. Neither name stays in the generic apply or interrupt path.

## Port plan

### Phase 0: freeze behavior

Build a scenario runner that can load a fixed world, run scripted actions, and dump the event stream and frames. Use the Java `BattleTest` and server tests as the oracle. Cover the first slice before any behavior moves.

The first slice uses one basic attack, one weapon skill, one effect, one amulet passive, one monster attack, and one duel. Guard cut, longsword auto attack, sunward amulet, and a goblin attack are enough.

### Phase 1: engine and catalog

Add `Scheduled`, the tick phases, the catalog loader, the effect container, the read-only ability and effect contexts, and the plugin registries. Keep the old combat code path running. Add tests for immediate follow-up ordering, due tick ordering, phase ordering, stale instance removal, and action id checks.

### Phase 2: generic core

Move validation, action state, effect lifecycle, damage, healing, stats, geometry, modes, frames, and persistence into `game/combat/core`. The temporary legacy behavior goes in `combat/legacy.rs`, not in the new core. `battle.rs` becomes a facade over the new state. The goal is to make the core independent of item and effect names, not to finish every behavior in this phase.

### Phase 3: first vertical slice

Port longsword auto attack, the guard cut skill, the guard cut effect, sunward amulet, and one monster attack through the plugin path. Do not delete the old branches yet. Run the same scenario through both paths and compare frames. Delete the old branches for this slice when the comparison passes.

This slice proves scheduling, before-resolve order, damage origin, after-hit order, carrier effects, effect ticks, monster actions, and frame output. Every later family follows this pattern.

### Phase 4: effects

Port all effect definitions and effect files. Start with stat-only effects and shields. Move to damage-over-time effects, consume triggers, control guards, displacement immunity, max HP effects, and boss effects. Remove `SHIELDS`, `SOFT_DEBUFFS`, `per_source`, and `period` when their last users are ported.

Each ported effect gets a scenario test and a frame comparison. A phase is done when the effect-id branches are gone from `legacy.rs` and `battle.rs`.

### Phase 5: abilities

Port auto attack families first, then weapon and armor skills, then amulet skills, then monster abilities. For each family, move the `weapon_power`, `after_hit`, and `self_skill` branches into that family's files, remove the family from legacy dispatch, and run its scenario tests.

Keep one event per tier. Do not collapse families into one event.

### Phase 6: items

Port every item passive to a carrier effect and link it in `equipment.json`. Remove the worn-item checks from the core. Port the remaining MMO item passives after MMO3D parity passes.

### Phase 7: monsters

Move the remaining `turn_mob` branches into species files. Port the black dragon ward, seal, prison, collector shared damage, enrage, regeneration, and area attacks. Remove species names from the generic combat core.

### Phase 8: cleanup

Delete `legacy.rs`. Strip `battle.rs` to the facade or remove it when callers move. Update the README with the new module map and event order. Run the full MMO3D parity suite and the Godot online tests.

The port is done when no item, ability, or effect key appears in `game/combat/core` outside data and generated registries.

## MMO3D behavior that must stay

The design must reproduce all of these before the old code is deleted.

- 3D distance including height, target radius, line of sight, and world clearance.
- Swing telegraphs with windup key, victim, start, end, reach, and yaw.
- Trident, long spear, lunge, and impale gap scaling.
- Dash and knockback with world collision.
- Monster area attacks, novas, enrage, regeneration, and shared damage.
- Black dragon ward, seal, and prison.
- Target inspection and target-changed cancellation.
- Duel, PvP, party, safe-zone, and arena rules.
- Equipment lock and combat gates.
- All current cooldowns, GCD, basic attack timing, effect stacking, shield absorption, and frame fields.
- All current status messages and rejection order.
- All current animation events and their field values.

No item or effect key appears in the generic core to implement any of these. The behavior lives in an ability file, an effect file, a species file, or data.

## Choices to confirm

The design recommends five choices before implementation.

1. Put the combat package at `src/game/combat`, with active ability behavior in `abilities/<family>/<tier>.rs` and generated event handlers in `events/handlers/abilities`.

2. Use generic effect lifecycle events and one effect file per effect. Do not create one event variant per effect. Keep one event variant per active ability tier.

3. Add a `Scheduled` event wrapper and the four tick phases. Keep gameplay FIFO inside each phase. Use the later phases for after-use work, action unlock, and frames.

4. Invoke hit-triggered and skill-triggered item passives from the owning handler, so their events keep the Java order. Use separate trigger events only for moments that do not sit between two events that need strict order, such as combat start and equip.

5. Generate normalized JSON under `data/combat` from the MMO YAML. Keep `equipment.json` for item data and admin editing. Do not read the MMO repository at runtime.

The first implementation step after approval is Phase 0 and the guard cut vertical slice. No item or effect port starts before that slice matches the Java output.

## Monster gear, tiers and boss balance

`data/monster_roster.json` gives every monster a home map, an expected tier,
its health and the player items it fights with. The dashboard's Monsters page
edits it and changes living monsters at once. `content/roster.rs` turns a row
into combat stats:

- Health is the number in the file. Armour never adds to it.
- Weapons, armour and jewellery add their player stats. Main hand and off hand
  skills are used in combat; armour skills and jewellery passives are not.
- A natural attack stays the basic attack. It grows with the main hand tier.

A map of tier N holds monsters of tier N and N+1 and few of N+2. Its bosses are
N+2. The home map is a label for the editor; spawn points decide where a
monster appears.

Bosses, except the Black Dragon, follow one more rule (constants in
`content/roster.rs`):

- Fury: after 90 seconds of fighting, damage grows 5% per second and movement
  up to 150%. It resets when the boss loses every target. Without it a careful
  ranged hero can solo any amount of health.

Balance bosses with health alone. Items grow too little per tier for two players
at +2 to win reliably, while solo wins never happen.

After changing a boss, check it with simulated teams:

```sh
BOSS=kharoz cargo test --release boss_balance_table -- --ignored --nocapture
BOSS=kharoz STEPS=9000,11000 cargo test --release boss_balance_grid -- --ignored --nocapture
```

Leave out `BOSS` to check them all, which takes about a minute.

## Safe zones

Every map is open PvP. Party members cannot hurt each other. The exceptions are
safe zones, green polygons drawn in the map editor (layer "Safe zones") and
stored in `world-edits/<region>-safe.json`.

- A hero in a zone cannot attack or be attacked, by players or monsters. Damage
  over time and debuffs from outside stop too. Two heroes in a duel may fight.
- Outside a zone a duel gives no cover: others can attack and kill a duelist,
  which ends the duel and counts as a normal death.
- A duel area is a circle of 50 m around the midpoint of the two heroes when the
  duel is accepted. Only those two receive it. Leaving starts a 3 s countdown and
  returning clears it. The first countdown to run out forfeits; if both run out in
  the same tick nobody loses. Travelling away or logging out also forfeits.
- When a duel ends, both heroes get back the health they had when it was accepted,
  less any damage others did to them meanwhile. A hero killed by an outsider stays
  dead. Cooldowns are not reset.
- Monsters cannot enter. They drop a target that steps in and walk around the
  zone. Saving a zone sends monsters standing on it back to a spawn point.
- A zone never touches a monster area or spawn point. Both saves check this.
- `Combatant::safe` is refreshed every tick; `CombatWorld::hostile` and
  `sheltered` read it. The client shows it as "Safe" or "PvP".
