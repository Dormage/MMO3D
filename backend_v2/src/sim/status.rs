//! State published to the dashboard. The loop writes, HTTP handlers read.

use std::sync::Mutex;
use std::sync::atomic::{AtomicU64, Ordering};

use serde_json::Value;

pub struct LiveStatus {
    tick: AtomicU64,
    players: Mutex<Vec<Value>>,
    monsters: Mutex<Vec<Value>>,
}

impl Default for LiveStatus {
    fn default() -> Self {
        Self::new()
    }
}

impl LiveStatus {
    pub fn new() -> Self {
        Self {
            tick: AtomicU64::new(0),
            players: Mutex::new(Vec::new()),
            monsters: Mutex::new(Vec::new()),
        }
    }

    pub fn tick(&self) -> u64 {
        self.tick.load(Ordering::Relaxed)
    }

    pub fn players(&self) -> Vec<Value> {
        self.players.lock().unwrap().clone()
    }

    pub fn monsters(&self) -> Vec<Value> {
        self.monsters.lock().unwrap().clone()
    }

    /// Dashboard rows produced by the 20-tick publish stage.
    pub fn publish(&self, tick: u64, players: Vec<Value>, monsters: Vec<Value>) {
        self.tick.store(tick, Ordering::Relaxed);
        *self.players.lock().unwrap() = players;
        *self.monsters.lock().unwrap() = monsters;
    }
}
