//! The event engine drains due events one at a time on the simulation thread.
//!
//! A handler returns follow-up events. They are queued after the current event
//! and processed in the same drain, in the order returned. Handler errors and
//! panics are logged and recorded in metrics; the loop keeps running.

use std::panic::{AssertUnwindSafe, catch_unwind};
use std::sync::Arc;
use std::time::Instant;

use crate::events::Event;
use crate::events::metrics::Metrics;
use crate::events::queue::{EventId, EventQueue};

pub struct Engine {
    queue: EventQueue,
    metrics: Arc<Metrics>,
}

impl Engine {
    pub fn new(metrics: Arc<Metrics>) -> Self {
        Self {
            queue: EventQueue::new(),
            metrics,
        }
    }

    pub fn enqueue(&mut self, event: Event) -> EventId {
        self.queue.push(event)
    }

    pub fn enqueue_at(&mut self, due_tick: u64, event: Event) -> EventId {
        self.queue.push_at(due_tick, event)
    }

    pub fn pending(&self) -> usize {
        self.queue.len()
    }

    /// Run every event whose due tick is at most `now_tick`.
    pub fn drain<F>(&mut self, now_tick: u64, handler: &mut F)
    where
        F: FnMut(Event) -> anyhow::Result<Vec<Event>>,
    {
        while let Some(envelope) = self.queue.pop_due(now_tick) {
            let envelope_id = envelope.id;
            let event = envelope.event;
            let name = event.name();
            let started = Instant::now();
            let outcome = catch_unwind(AssertUnwindSafe(|| handler(event)));
            let elapsed = started.elapsed();
            match outcome {
                Ok(Ok(follow_ups)) => {
                    self.metrics.report(name, elapsed, None);
                    for follow_up in follow_ups {
                        self.queue.push_child(envelope_id, follow_up);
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
