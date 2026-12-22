//! State published to the dashboard. The loop writes, HTTP handlers read.

use std::collections::HashMap;
use std::sync::Mutex;
use std::sync::atomic::{AtomicU64, Ordering};

use serde_json::Value;

pub struct LiveStatus {
    tick: AtomicU64,
    players: Mutex<Vec<Value>>,
    monsters: Mutex<Vec<Value>>,
    characters: Mutex<HashMap<i64, Value>>,
    npcs: Mutex<Vec<Value>>,
    editor_live: Mutex<HashMap<String, Value>>,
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
            characters: Mutex::new(HashMap::new()),
            npcs: Mutex::new(Vec::new()),
            editor_live: Mutex::new(HashMap::new()),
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

    pub fn character(&self, id: i64) -> Option<Value> {
        self.characters.lock().unwrap().get(&id).cloned()
    }

    pub fn npcs(&self) -> Vec<Value> {
        self.npcs.lock().unwrap().clone()
    }

    pub fn editor_live(&self, region: &str) -> Value {
        self.editor_live
            .lock()
            .unwrap()
            .get(region)
            .cloned()
            .unwrap_or_else(|| serde_json::json!({"tick": 0, "actors": []}))
    }

    /// Dashboard rows produced by the 20-tick publish stage.
    pub fn publish(
        &self,
        tick: u64,
        players: Vec<Value>,
        monsters: Vec<Value>,
        characters: HashMap<i64, Value>,
        npcs: Vec<Value>,
        editor_live: HashMap<String, Value>,
    ) {
        self.tick.store(tick, Ordering::Relaxed);
        *self.players.lock().unwrap() = players;
        *self.monsters.lock().unwrap() = monsters;
        *self.characters.lock().unwrap() = characters;
        *self.npcs.lock().unwrap() = npcs;
        *self.editor_live.lock().unwrap() = editor_live;
    }
}
