//! The event engine drains due events one at a time on the simulation thread.
//!
//! A handler returns follow-up events. They are queued after the current event
//! and processed in the same drain, in the order returned. Handler errors and
//! panics are logged and recorded in metrics; the loop keeps running.

use std::panic::{AssertUnwindSafe, catch_unwind};
use std::sync::Arc;
use std::time::Instant;

use crate::events::Event;
use crate::events::event::Phase;
use crate::events::metrics::Metrics;
use crate::events::queue::{EventId, EventQueue};

pub struct Engine {
    queue: EventQueue,
    metrics: Arc<Metrics>,
    current_tick: u64,
}

impl Engine {
    pub fn new(metrics: Arc<Metrics>) -> Self {
        Self {
            queue: EventQueue::new(),
            metrics,
            current_tick: 0,
        }
    }

    pub fn enqueue(&mut self, event: Event) -> EventId {
        match event {
            Event::Scheduled { at, phase, event } => {
                let due_tick = at.max(self.current_tick);
                let phase = if at <= self.current_tick {
                    phase.max(Phase::Simulation)
                } else {
                    phase
                };
                self.queue.push_scheduled(None, due_tick, phase, *event)
            }
            event => self.queue.push(event),
        }
    }

    pub fn enqueue_at(&mut self, due_tick: u64, event: Event) -> EventId {
        match event {
            Event::Scheduled { at, phase, event } => {
                self.queue
                    .push_scheduled(None, due_tick.max(at), phase, *event)
            }
            event => self.queue.push_at(due_tick, event),
        }
    }

    pub fn pending(&self) -> usize {
        self.queue.len()
    }

    /// Run every event whose due tick is at most `now_tick`.
    pub fn drain<F>(&mut self, now_tick: u64, handler: &mut F)
    where
        F: FnMut(Event) -> anyhow::Result<Vec<Event>>,
    {
        self.current_tick = now_tick;
        while let Some(envelope) = self.queue.pop_due(now_tick) {
            let envelope_id = envelope.id;
            let envelope_phase = envelope.phase;
            let mut event = envelope.event;
            while let Event::Turn { event: inner, .. } = event {
                event = *inner;
            }
            let name = event.name();
            let started = Instant::now();
            let outcome = catch_unwind(AssertUnwindSafe(|| handler(event)));
            let elapsed = started.elapsed();
            match outcome {
                Ok(Ok(follow_ups)) => {
                    self.metrics.report(name, elapsed, None);
                    for follow_up in follow_ups {
                        match follow_up {
                            Event::Scheduled { at, phase, event } => {
                                let due_tick = at.max(now_tick);
                                let phase = if at <= now_tick {
                                    phase.max(envelope_phase)
                                } else {
                                    phase
                                };
                                self.queue.push_scheduled(
                                    Some(envelope_id),
                                    due_tick,
                                    phase,
                                    *event,
                                );
                            }
                            event => {
                                self.queue.push_child(envelope_id, event);
                            }
                        }
                    }
                }
                Ok(Err(error)) => {
                    self.metrics.report(name, elapsed, Some("error"));
                    eprintln!("[event {name}] failed: {error:#}");
                }
                Err(_) => {
                    self.metrics.report(name, elapsed, Some("panic"));
                    eprintln!("[event {name}] panicked");
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::events::tick::TickEvent;

    fn tick(value: u64) -> Event {
        Event::Tick(TickEvent::Tick { tick: value })
    }

    #[test]
    fn follow_up_events_run_in_the_same_drain() {
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(tick(1));
        let mut seen = Vec::new();
        engine.drain(0, &mut |event| {
            if let Event::Tick(TickEvent::Tick { tick }) = &event {
                seen.push(*tick);
                if *tick == 1 {
                    return Ok(vec![tick_event(2), tick_event(3)]);
                }
            }
            Ok(Vec::new())
        });
        assert_eq!(seen, [1, 2, 3]);
        assert_eq!(engine.pending(), 0);
    }

    fn tick_event(value: u64) -> Event {
        tick(value)
    }

    #[test]
    fn failing_handler_does_not_stop_later_events() {
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(tick(1));
        engine.enqueue(tick(2));
        let mut seen = Vec::new();
        engine.drain(0, &mut |event| {
            if let Event::Tick(TickEvent::Tick { tick }) = &event {
                if *tick == 1 {
                    anyhow::bail!("expected failure");
                }
                seen.push(*tick);
            }
            Ok(Vec::new())
        });
        assert_eq!(seen, [2]);
        assert_eq!(engine.pending(), 0);
    }

    #[test]
    fn panicking_handler_does_not_stop_later_events() {
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(tick(1));
        engine.enqueue(tick(2));
        let mut seen = Vec::new();
        engine.drain(0, &mut |event| {
            if let Event::Tick(TickEvent::Tick { tick }) = &event {
                assert_ne!(*tick, 1, "intentional panic");
                seen.push(*tick);
            }
            Ok(Vec::new())
        });
        assert_eq!(seen, [2]);
    }

    #[test]
    fn scheduled_events_use_their_phase_order() {
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(tick(1));
        let mut seen = Vec::new();
        engine.drain(1, &mut |event| {
            if let Event::Tick(TickEvent::Tick { tick: value }) = event {
                seen.push(value);
                if value == 1 {
                    return Ok(vec![
                        Event::Scheduled {
                            at: 1,
                            phase: Phase::Presentation,
                            event: Box::new(tick(2)),
                        },
                        Event::Scheduled {
                            at: 1,
                            phase: Phase::Cleanup,
                            event: Box::new(tick(3)),
                        },
                    ]);
                }
            }
            Ok(Vec::new())
        });
        assert_eq!(seen, [1, 3, 2]);
    }

    #[test]
    fn a_later_phase_can_still_be_scheduled_on_the_current_tick() {
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(tick(1));
        let mut seen = Vec::new();
        engine.drain(1, &mut |event| {
            if let Event::Tick(TickEvent::Tick { tick: value }) = event {
                seen.push(value);
                if value == 1 {
                    return Ok(vec![
                        Event::Scheduled {
                            at: 1,
                            phase: Phase::Unlock,
                            event: Box::new(tick(2)),
                        },
                        tick(3),
                    ]);
                }
            }
            Ok(Vec::new())
        });
        assert_eq!(seen, [1, 3, 2]);
    }

    #[test]
    fn future_scheduled_events_wait_for_their_tick() {
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(tick(1));
        let mut seen = Vec::new();
        {
            let mut record = |event: Event| {
                if let Event::Tick(TickEvent::Tick { tick: value }) = event {
                    seen.push(value);
                    if value == 1 {
                        return Ok(vec![Event::Scheduled {
                            at: 4,
                            phase: Phase::Cleanup,
                            event: Box::new(tick(4)),
                        }]);
                    }
                }
                Ok(Vec::new())
            };
            engine.drain(1, &mut record);
            assert_eq!(engine.pending(), 1);
            engine.drain(3, &mut record);
        }
        assert_eq!(seen, [1]);
        let mut record = |event: Event| {
            if let Event::Tick(TickEvent::Tick { tick: value }) = event {
                seen.push(value);
            }
            Ok(Vec::new())
        };
        engine.drain(4, &mut record);
        assert_eq!(seen, [1, 4]);
    }

    #[test]
    fn events_for_later_ticks_wait() {
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue_at(5, tick(5));
        let mut seen = Vec::new();
        {
            let mut record = |event: Event| {
                if let Event::Tick(TickEvent::Tick { tick }) = &event {
                    seen.push(*tick);
                }
                Ok(Vec::new())
            };
            engine.drain(4, &mut record);
            assert_eq!(engine.pending(), 1);
            engine.drain(5, &mut record);
        }
        assert_eq!(seen, [5]);
    }
}
