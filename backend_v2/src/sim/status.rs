//! State published to the dashboard. The loop writes, HTTP handlers read.

use std::collections::HashMap;
use std::sync::atomic::{AtomicBool, AtomicI64, AtomicU64, Ordering};
use std::sync::mpsc::{self, SyncSender, TrySendError};
use std::sync::{Arc, Mutex};

use serde_json::Value;

use crate::clock;
use crate::sim::dashboard::DashboardInput;

const DASHBOARD_LEASE_MS: i64 = 5_000;

#[derive(Clone, Copy)]
struct WatchedCharacter {
    id: i64,
    until_ms: i64,
}

pub struct LiveStatus {
    tick: AtomicU64,
    players: Mutex<Vec<Value>>,
    monsters: Mutex<Vec<Value>>,
    characters: Mutex<HashMap<i64, Value>>,
    npcs: Mutex<Vec<Value>>,
    editor_live: Mutex<HashMap<String, Value>>,
    dashboard: Mutex<Option<SyncSender<DashboardInput>>>,
    published: AtomicU64,
    waiting_for_publish: AtomicBool,
    last_read_ms: AtomicI64,
    refresh_requested: AtomicBool,
    watched_character: Mutex<Option<WatchedCharacter>>,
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
            dashboard: Mutex::new(None),
            published: AtomicU64::new(0),
            waiting_for_publish: AtomicBool::new(false),
            last_read_ms: AtomicI64::new(0),
            refresh_requested: AtomicBool::new(false),
            watched_character: Mutex::new(None),
        }
    }

    pub fn tick(&self) -> u64 {
        self.tick.load(Ordering::Relaxed)
    }

    /// Record that an admin route read live state. The simulation publishes
    /// every 200 ms while this lease is fresh and skips the work otherwise.
    /// The first read after an idle period also asks for the next tick, so an
    /// opening dashboard does not wait for the 200 ms cadence.
    pub fn mark_dashboard_read(&self) -> bool {
        let now = clock::now_ms();
        let previous = self.last_read_ms.swap(now, Ordering::Relaxed);
        let activated = previous == 0 || now.saturating_sub(previous) > DASHBOARD_LEASE_MS;
        if activated {
            self.refresh_requested.store(true, Ordering::Release);
            self.waiting_for_publish.store(true, Ordering::Release);
        }
        activated || self.waiting_for_publish.load(Ordering::Acquire)
    }

    /// Record that `/api/character` is showing one character. Only that
    /// character's bag and stats are serialized until the lease expires.
    pub fn mark_character_read(&self, id: i64) -> bool {
        let now = clock::now_ms();
        let previous_read = self.last_read_ms.swap(now, Ordering::Relaxed);
        let changed = {
            let mut watched = self.watched_character.lock().unwrap();
            let changed = (*watched).map(|watched| watched.id) != Some(id);
            *watched = Some(WatchedCharacter {
                id,
                until_ms: now + DASHBOARD_LEASE_MS,
            });
            changed
        };
        let activated =
            previous_read == 0 || now.saturating_sub(previous_read) > DASHBOARD_LEASE_MS;
        if activated || changed {
            self.refresh_requested.store(true, Ordering::Release);
            self.waiting_for_publish.store(true, Ordering::Release);
        }
        activated || changed || self.waiting_for_publish.load(Ordering::Acquire)
    }

    pub fn dashboard_active(&self, now_ms: i64) -> bool {
        let last = self.last_read_ms.load(Ordering::Relaxed);
        last > 0 && now_ms.saturating_sub(last) <= DASHBOARD_LEASE_MS
    }

    pub fn take_refresh_request(&self) -> bool {
        self.refresh_requested.swap(false, Ordering::AcqRel)
    }

    pub fn published(&self) -> u64 {
        self.published.load(Ordering::Acquire)
    }

    /// After an idle dashboard opens, give the simulation one publish so the
    /// first API reads see fresh rows instead of the rows from the last time
    /// the dashboard was open.
    pub async fn wait_for_publish(&self, before: u64) {
        let deadline = tokio::time::Instant::now() + std::time::Duration::from_millis(100);
        while self.published() == before && tokio::time::Instant::now() < deadline {
            tokio::time::sleep(std::time::Duration::from_millis(2)).await;
        }
    }

    pub fn watched_character(&self, now_ms: i64) -> Option<i64> {
        match *self.watched_character.lock().unwrap() {
            Some(watched) if now_ms <= watched.until_ms => Some(watched.id),
            _ => None,
        }
    }

    /// Start the thread that builds dashboard JSON. Returns an error when the
    /// process cannot spawn the thread; callers can still publish inline.
    pub fn start_dashboard_worker(self: &Arc<Self>) -> std::io::Result<()> {
        let mut dashboard = self.dashboard.lock().unwrap();
        if dashboard.is_some() {
            return Ok(());
        }
        let (sender, receiver) = mpsc::sync_channel::<DashboardInput>(1);
        let live = Arc::downgrade(self);
        std::thread::Builder::new()
            .name("dashboard".to_string())
            .spawn(move || {
                while let Ok(mut input) = receiver.recv() {
                    while let Ok(newer) = receiver.try_recv() {
                        input = newer;
                    }
                    let Some(live) = live.upgrade() else {
                        break;
                    };
                    let tick = input.tick;
                    let rows = input.build();
                    live.publish(
                        tick,
                        rows.players,
                        rows.monsters,
                        rows.characters,
                        rows.npcs,
                        rows.editor_live,
                    );
                }
            })?;
        *dashboard = Some(sender);
        Ok(())
    }

    /// Hand a snapshot to the dashboard worker. Returns the input only when
    /// no worker is running so the caller can build it inline. A full queue
    /// drops the newest snapshot instead of blocking the simulation thread.
    pub fn queue_dashboard(&self, input: DashboardInput) -> Option<DashboardInput> {
        let sender = self.dashboard.lock().unwrap().clone();
        let Some(sender) = sender else {
            return Some(input);
        };
        match sender.try_send(input) {
            Ok(()) | Err(TrySendError::Full(_)) => None,
            Err(TrySendError::Disconnected(input)) => Some(input),
        }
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
        self.waiting_for_publish.store(false, Ordering::Release);
        self.published.fetch_add(1, Ordering::Release);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Duration;

    #[tokio::test]
    async fn demand_reads_wait_for_a_publish() {
        let live = Arc::new(LiveStatus::new());
        assert!(live.mark_dashboard_read());
        assert!(live.mark_dashboard_read());
        let before = live.published();
        let publisher = live.clone();
        tokio::spawn(async move {
            tokio::time::sleep(Duration::from_millis(5)).await;
            publisher.publish(
                1,
                Vec::new(),
                Vec::new(),
                HashMap::new(),
                Vec::new(),
                HashMap::new(),
            );
        });
        live.wait_for_publish(before).await;
        assert!(!live.mark_dashboard_read());
        assert_eq!(live.tick(), 1);
    }
}
