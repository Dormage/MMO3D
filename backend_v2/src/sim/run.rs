//! The simulation thread loop.
//!
//! Timing mirrors Java `GameLoop.runLoop`: a 10 ms tick, immediate first tick,
//! up to five catch-up ticks after a stall, and a reset when still behind.

use std::sync::mpsc::{Receiver, RecvTimeoutError};
use std::time::{Duration, Instant};

use crate::clock;
use crate::events::handlers::dispatch;
use crate::events::{Engine, Event, TickEvent};
use crate::sim::state::Sim;
use crate::sim::{SimHandle, SimInput};

const TICK: Duration = Duration::from_millis(10);
const MAX_CATCH_UP_TICKS: u32 = 5;

pub fn run(mut sim: Sim, mut engine: Engine, input: Receiver<SimInput>) {
    let mut next_tick_at = Instant::now();
    'outer: loop {
        // Wait for the next tick, folding external events into the queue as
        // they arrive so dashboard and network work starts on the next drain.
        loop {
            let now = Instant::now();
            if now >= next_tick_at {
                break;
            }
            match input.recv_timeout(next_tick_at - now) {
                Ok(SimInput::Event(event)) => {
                    engine.enqueue(event);
                }
                Ok(SimInput::Shutdown) => break 'outer,
                Err(RecvTimeoutError::Timeout) => break,
                Err(RecvTimeoutError::Disconnected) => break 'outer,
            }
        }

        let mut catch_up_ticks = 0;
        loop {
            while let Ok(message) = input.try_recv() {
                match message {
                    SimInput::Event(event) => {
                        engine.enqueue(event);
                    }
                    SimInput::Shutdown => break 'outer,
                }
            }
            run_tick(&mut sim, &mut engine);
            catch_up_ticks += 1;
            next_tick_at += TICK;
            let now = Instant::now();
            if now < next_tick_at || catch_up_ticks >= MAX_CATCH_UP_TICKS {
                if now >= next_tick_at {
                    next_tick_at = now + TICK;
                }
                break;
            }
        }
    }
    sim.shutdown();
}

fn run_tick(sim: &mut Sim, engine: &mut Engine) {
    sim.now_ms = clock::now_ms();
    engine.enqueue(Event::Tick(TickEvent::Tick { tick: sim.tick }));
    let current_tick = sim.tick;
    engine.drain(current_tick, &mut |event| dispatch(sim, event));
    sim.tick += 1;
}

/// Used by `main` to build the channel pair handed to the loop.
pub fn channel() -> (SimHandle, Receiver<SimInput>) {
    let (sender, receiver) = std::sync::mpsc::channel();
    (SimHandle::new(sender), receiver)
}
