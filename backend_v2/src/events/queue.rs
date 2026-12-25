//! Event queue with the same ordering rules as the Java `ServerEventQueue`.
//!
//! Lower due tick first, then phase, then actor lane, then stage priority and
//! insertion order. Immediate events use due tick 0 and therefore run before
//! any later scheduled event. A scheduled event whose tick has passed is due
//! on the next drain.

use std::cmp::Reverse;
use std::collections::{BinaryHeap, HashMap};

use crate::events::Event;
use crate::events::event::Phase;

pub type EventId = u64;

#[derive(Debug)]
pub struct Envelope {
    pub id: EventId,
    pub parent: Option<EventId>,
    pub due_tick: u64,
    pub phase: Phase,
    pub priority: u8,
    pub seq: u64,
    pub event: Event,
}

pub struct EventQueue {
    heap: BinaryHeap<Reverse<(u64, Phase, u8, u64, u8, u64, EventId)>>,
    entries: HashMap<EventId, Envelope>,
    next_id: EventId,
    next_seq: u64,
}

impl Default for EventQueue {
    fn default() -> Self {
        Self::new()
    }
}

fn inner(event: &Event) -> &Event {
    match event {
        Event::Turn { event, .. } | Event::Scheduled { event, .. } => inner(event),
        event => event,
    }
}

/// Non-turn work runs first, then heroes in insertion order, then monsters in
/// insertion order. Within one actor, these stage priorities follow Java's
/// turn order: effects, housekeeping and attack, action commit and resolve,
/// monster heartbeat and regeneration around the monster turn.
fn priority(event: &Event) -> u8 {
    match inner(event) {
        Event::Social(crate::events::SocialEvent::Tick { .. }) => 1,
        Event::Arena(crate::events::ArenaEvent::Before { .. }) => 2,
        Event::Combat(crate::events::CombatEvent::RaidTick {}) => 3,
        Event::Combat(crate::events::CombatEvent::MonsterPopulationDue { .. }) => 4,
        Event::Combat(crate::events::CombatEvent::MonsterDecideDue { .. }) => 5,
        Event::Combat(crate::events::CombatEvent::MonsterMoveDue { .. }) => 6,
        Event::Gathering(crate::events::GatheringEvent::Respawn { .. }) => 9,
        Event::Combat(crate::events::CombatEvent::EffectTickDue { monster: false, .. }) => 10,
        Event::Combat(crate::events::CombatEvent::EffectExpireDue { monster: false, .. }) => 11,
        Event::Combat(crate::events::CombatEvent::HeroUpdateDue { .. }) => 20,
        Event::Combat(crate::events::CombatEvent::AutoAttackDue { .. }) => 21,
        Event::Combat(crate::events::CombatEvent::MonsterIncomingTarget { .. }) => 21,
        Event::Combat(crate::events::CombatEvent::MonsterHeartbeatDue { .. }) => 30,
        Event::Combat(crate::events::CombatEvent::EffectTickDue { monster: true, .. }) => 40,
        Event::Combat(crate::events::CombatEvent::EffectExpireDue { monster: true, .. }) => 45,
        Event::Combat(crate::events::CombatEvent::ActionCommitted { .. }) => 46,
        Event::Combat(crate::events::CombatEvent::ActionResolved { .. }) => 47,
        Event::Combat(crate::events::CombatEvent::MonsterActionResolved { .. }) => 48,
        Event::Combat(crate::events::CombatEvent::MonsterThinkDue { .. }) => 50,
        Event::Combat(crate::events::CombatEvent::MonsterRegenDue { .. }) => 60,
        Event::Survival(crate::events::SurvivalEvent::Start { .. }) => 8,
        Event::Survival(crate::events::SurvivalEvent::Spawn { .. }) => 8,
        Event::Arena(crate::events::ArenaEvent::After { .. }) => 70,
        Event::Survival(crate::events::SurvivalEvent::After { .. }) => 71,
        _ => 20,
    }
}

fn lane(event: &Event) -> (u8, u64) {
    match event {
        Event::Turn { lane, .. } => *lane,
        Event::Scheduled { event, .. } => lane(event),
        _ => (0, 0),
    }
}

impl EventQueue {
    pub fn new() -> Self {
        Self {
            heap: BinaryHeap::new(),
            entries: HashMap::new(),
            next_id: 1,
            next_seq: 0,
        }
    }

    pub fn len(&self) -> usize {
        self.entries.len()
    }

    pub fn is_empty(&self) -> bool {
        self.entries.is_empty()
    }

    /// Queue an event that is due on the next drain.
    pub fn push(&mut self, event: Event) -> EventId {
        self.insert(None, 0, Phase::Simulation, event)
    }

    /// Queue an event for a specific tick in the simulation phase.
    pub fn push_at(&mut self, due_tick: u64, event: Event) -> EventId {
        self.insert(None, due_tick, Phase::Simulation, event)
    }

    /// Queue an event for a specific tick and phase.
    pub fn push_scheduled(
        &mut self,
        parent: Option<EventId>,
        due_tick: u64,
        phase: Phase,
        event: Event,
    ) -> EventId {
        self.insert(parent, due_tick, phase, event)
    }

    /// Queue a follow-up produced by the handler for `parent`.
    ///
    /// Follow-ups are always due now, matching Java handlers that enqueue new
    /// events from inside a handler.
    pub fn push_child(&mut self, parent: EventId, event: Event) -> EventId {
        self.insert(Some(parent), 0, Phase::Simulation, event)
    }

    fn insert(
        &mut self,
        parent: Option<EventId>,
        due_tick: u64,
        phase: Phase,
        event: Event,
    ) -> EventId {
        let id = self.next_id;
        self.next_id += 1;
        let seq = self.next_seq;
        self.next_seq += 1;
        let priority = priority(&event);
        let (lane_kind, lane_order) = lane(&event);
        self.heap.push(Reverse((
            due_tick, phase, lane_kind, lane_order, priority, seq, id,
        )));
        self.entries.insert(
            id,
            Envelope {
                id,
                parent,
                due_tick,
                phase,
                priority,
                seq,
                event,
            },
        );
        id
    }

    pub fn pop_due(&mut self, now_tick: u64) -> Option<Envelope> {
        let Reverse((due_tick, _, _, _, _, _, id)) = *self.heap.peek()?;
        if due_tick > now_tick {
            return None;
        }
        self.heap.pop();
        self.entries.remove(&id)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::events::tick::TickEvent;

    fn tick(tick: u64) -> Event {
        Event::Tick(TickEvent::Tick { tick })
    }

    fn drain(queue: &mut EventQueue, now_tick: u64) -> Vec<Envelope> {
        let mut drained = Vec::new();
        while let Some(envelope) = queue.pop_due(now_tick) {
            drained.push(envelope);
        }
        drained
    }

    fn ticks(envelopes: &[Envelope]) -> Vec<u64> {
        envelopes
            .iter()
            .map(|envelope| match &envelope.event {
                Event::Tick(TickEvent::Tick { tick }) => *tick,
                other => panic!("unexpected event: {other:?}"),
            })
            .collect()
    }

    #[test]
    fn immediate_events_run_in_insertion_order() {
        let mut queue = EventQueue::new();
        queue.push(tick(1));
        queue.push(tick(2));
        assert_eq!(ticks(&drain(&mut queue, 0)), [1, 2]);
        assert!(queue.is_empty());
    }

    #[test]
    fn scheduled_events_wait_for_their_tick() {
        let mut queue = EventQueue::new();
        queue.push_at(5, tick(5));
        queue.push(tick(0));
        assert_eq!(ticks(&drain(&mut queue, 0)), [0]);
        assert!(drain(&mut queue, 4).is_empty());
        assert_eq!(ticks(&drain(&mut queue, 5)), [5]);
    }

    #[test]
    fn immediate_events_sort_before_scheduled_ones() {
        let mut queue = EventQueue::new();
        queue.push_at(1, tick(1));
        queue.push(tick(0));
        assert_eq!(ticks(&drain(&mut queue, 10)), [0, 1]);
    }

    #[test]
    fn equal_due_ticks_keep_insertion_order() {
        let mut queue = EventQueue::new();
        queue.push_at(5, tick(1));
        queue.push_at(5, tick(2));
        queue.push_at(5, tick(3));
        assert_eq!(ticks(&drain(&mut queue, 5)), [1, 2, 3]);
    }

    #[test]
    fn earlier_due_ticks_run_first() {
        let mut queue = EventQueue::new();
        queue.push_at(9, tick(9));
        queue.push_at(3, tick(3));
        queue.push_at(6, tick(6));
        assert_eq!(ticks(&drain(&mut queue, 20)), [3, 6, 9]);
    }

    #[test]
    fn phases_order_events_that_share_a_due_tick() {
        let mut queue = EventQueue::new();
        queue.push_scheduled(None, 5, Phase::Presentation, tick(1));
        queue.push_scheduled(None, 5, Phase::Cleanup, tick(2));
        queue.push_scheduled(None, 5, Phase::Simulation, tick(3));
        queue.push_scheduled(None, 5, Phase::Unlock, tick(4));
        assert_eq!(ticks(&drain(&mut queue, 5)), [3, 2, 4, 1]);
    }

    #[test]
    fn insertions_in_one_phase_keep_their_order() {
        let mut queue = EventQueue::new();
        queue.push_scheduled(None, 5, Phase::Cleanup, tick(1));
        queue.push_scheduled(None, 5, Phase::Cleanup, tick(2));
        queue.push_scheduled(None, 5, Phase::Cleanup, tick(3));
        assert_eq!(ticks(&drain(&mut queue, 5)), [1, 2, 3]);
    }

    #[test]
    fn immediate_events_run_before_scheduled_events_due_now() {
        let mut queue = EventQueue::new();
        queue.push_scheduled(None, 5, Phase::Simulation, tick(1));
        queue.push(tick(2));
        assert_eq!(ticks(&drain(&mut queue, 5)), [2, 1]);
    }

    #[test]
    fn monster_turn_phases_keep_their_java_order() {
        use crate::events::CombatEvent;
        let mut queue = EventQueue::new();
        queue.push_scheduled(
            None,
            5,
            Phase::Simulation,
            Event::Combat(CombatEvent::MonsterRegenDue { actor: 1 }),
        );
        queue.push_scheduled(
            None,
            5,
            Phase::Simulation,
            Event::Combat(CombatEvent::MonsterThinkDue {
                actor: 1,
                target: None,
            }),
        );
        queue.push_scheduled(
            None,
            5,
            Phase::Simulation,
            Event::Combat(CombatEvent::EffectTickDue {
                target: 1,
                instance: 0,
                monster: true,
            }),
        );
        queue.push_scheduled(
            None,
            5,
            Phase::Simulation,
            Event::Combat(CombatEvent::MonsterHeartbeatDue { actor: 1 }),
        );
        let names: Vec<_> = drain(&mut queue, 5)
            .into_iter()
            .map(|envelope| envelope.event.name())
            .collect();
        assert_eq!(
            names,
            [
                "combat.monster_heartbeat_due",
                "combat.effect_tick_due",
                "combat.monster_think_due",
                "combat.monster_regen_due",
            ]
        );
    }

    #[test]
    fn actor_lanes_keep_one_turn_ahead_of_the_next_actor() {
        use crate::events::CombatEvent;
        fn turn(lane: (u8, u64), event: CombatEvent) -> Event {
            Event::Turn {
                lane,
                event: Box::new(Event::Combat(event)),
            }
        }
        let mut queue = EventQueue::new();
        queue.push_scheduled(
            None,
            5,
            Phase::Simulation,
            turn(
                (1, 1),
                CombatEvent::EffectTickDue {
                    target: 1,
                    instance: 1,
                    monster: false,
                },
            ),
        );
        queue.push_scheduled(
            None,
            5,
            Phase::Simulation,
            turn((1, 2), CombatEvent::HeroUpdateDue { actor: 2 }),
        );
        queue.push_scheduled(
            None,
            5,
            Phase::Simulation,
            turn((1, 1), CombatEvent::HeroUpdateDue { actor: 1 }),
        );
        queue.push_scheduled(
            None,
            5,
            Phase::Simulation,
            turn((2, 1), CombatEvent::MonsterHeartbeatDue { actor: 3 }),
        );
        queue.push_scheduled(
            None,
            5,
            Phase::Simulation,
            turn((2, 2), CombatEvent::MonsterRegenDue { actor: 4 }),
        );
        let names: Vec<_> = drain(&mut queue, 5)
            .into_iter()
            .map(|envelope| envelope.event.name())
            .collect();
        assert_eq!(
            names,
            [
                "combat.effect_tick_due",
                "combat.hero_update_due",
                "combat.hero_update_due",
                "combat.monster_heartbeat_due",
                "combat.monster_regen_due",
            ]
        );
    }

    #[test]
    fn follow_up_events_record_their_parent() {
        let mut queue = EventQueue::new();
        let parent = queue.push(tick(1));
        let envelope = queue.pop_due(0).unwrap();
        assert_eq!(envelope.parent, None);
        let child = queue.push_child(parent, tick(2));
        let envelope = queue.pop_due(0).unwrap();
        assert_eq!(envelope.id, child);
        assert_eq!(envelope.parent, Some(parent));
        assert_eq!(envelope.phase, Phase::Simulation);
    }
}
