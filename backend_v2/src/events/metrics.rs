//! Event execution metrics, aggregated away from the simulation thread.
//!
//! Mirrors `server/event/EventMetricsService.java`. `report` never blocks the
//! caller: samples go into a bounded queue, and one consumer thread folds them
//! into one-second buckets. Snapshots expose the completed buckets from the
//! last five minutes plus queue and consumer diagnostics.

use std::collections::{BTreeMap, VecDeque};
use std::sync::atomic::{AtomicBool, AtomicI64, AtomicU64, AtomicUsize, Ordering};
use std::sync::mpsc::{self, Receiver, RecvTimeoutError, SyncSender, TrySendError};
use std::sync::{Arc, Mutex};
use std::thread::JoinHandle;
use std::time::Duration;

use serde_json::{Value, json};

use crate::clock;

pub const BUCKET_INTERVAL_MS: i64 = 1_000;
pub const RETENTION_MS: i64 = 5 * 60 * 1_000;
const CONSUMER_BATCH_SIZE: usize = 1_024;
const DEFAULT_QUEUE_CAPACITY: usize = 8_192;
const POLL_TIMEOUT: Duration = Duration::from_millis(100);

#[derive(Debug)]
struct Sample {
    event_type: &'static str,
    duration_nanos: u64,
    error_type: Option<&'static str>,
    completed_at_ms: i64,
}

struct Shared {
    published: Mutex<Value>,
    queue_depth: AtomicUsize,
    dropped_samples: AtomicU64,
    consumer_running: AtomicBool,
    consumer_failures: AtomicU64,
    last_consumer_failure: Mutex<Option<String>>,
    processed_samples: AtomicU64,
    last_processed_at_ms: AtomicI64,
    last_published_bucket_ms: AtomicI64,
    published_snapshot_count: AtomicU64,
}

/// Handle used by the simulation thread and the dashboard.
pub struct Metrics {
    sender: Mutex<Option<SyncSender<Sample>>>,
    receiver: Mutex<Option<Receiver<Sample>>>,
    shared: Arc<Shared>,
    consumer: Mutex<Option<JoinHandle<()>>>,
    accepting: AtomicBool,
}

impl Metrics {
    pub fn new() -> Self {
        Self::with_capacity(DEFAULT_QUEUE_CAPACITY)
    }

    /// A metrics handle that records nothing. Used by tests and headless tools.
    pub fn disabled() -> Self {
        Self {
            sender: Mutex::new(None),
            receiver: Mutex::new(None),
            shared: Arc::new(Shared::new()),
            consumer: Mutex::new(None),
            accepting: AtomicBool::new(false),
        }
    }

    pub fn with_capacity(capacity: usize) -> Self {
        let (sender, receiver) = mpsc::sync_channel(capacity);
        Self {
            sender: Mutex::new(Some(sender)),
            receiver: Mutex::new(Some(receiver)),
            shared: Arc::new(Shared::new()),
            consumer: Mutex::new(None),
            accepting: AtomicBool::new(true),
        }
    }

    /// True while samples are accepted, matching `EventMetricsService.isEnabled`.
    pub fn is_enabled(&self) -> bool {
        self.accepting.load(Ordering::Acquire)
    }

    pub fn start(&self) {
        if !self.accepting.load(Ordering::Acquire) {
            return;
        }
        let mut consumer = self.consumer.lock().unwrap();
        if consumer.is_some() {
            return;
        }
        let receiver = match self.receiver.lock().unwrap().take() {
            Some(receiver) => receiver,
            None => return,
        };
        let shared = Arc::clone(&self.shared);
        self.shared.consumer_running.store(true, Ordering::Release);
        match std::thread::Builder::new()
            .name("event-metrics".to_string())
            .spawn(move || consume(receiver, shared))
        {
            Ok(handle) => *consumer = Some(handle),
            Err(error) => {
                self.shared.consumer_running.store(false, Ordering::Release);
                self.shared
                    .consumer_failures
                    .fetch_add(1, Ordering::Relaxed);
                *self.shared.last_consumer_failure.lock().unwrap() =
                    Some(format!("failed to start consumer thread: {error}"));
                eprintln!("[metrics] failed to start consumer thread: {error}");
            }
        }
    }

    /// Stop accepting samples and wait for the consumer to drain its queue.
    pub fn stop(&self) {
        if !self.accepting.load(Ordering::Acquire) {
            return;
        }
        self.accepting.store(false, Ordering::Release);
        // Dropping the sender closes the channel after queued samples drain.
        self.sender.lock().unwrap().take();
        let handle = self.consumer.lock().unwrap().take();
        if let Some(handle) = handle {
            let _ = handle.join();
        }
    }

    /// Record one handler execution. Never blocks.
    pub fn report(
        &self,
        event_type: &'static str,
        duration: Duration,
        error_type: Option<&'static str>,
    ) {
        if !self.accepting.load(Ordering::Acquire) {
            return;
        }
        let sender = self.sender.lock().unwrap();
        let Some(sender) = sender.as_ref() else {
            return;
        };
        let sample = Sample {
            event_type,
            duration_nanos: duration.as_nanos().min(u128::from(u64::MAX)) as u64,
            error_type,
            completed_at_ms: clock::now_ms(),
        };
        // Count the sample before publishing it so the consumer can never
        // decrement the depth before the matching increment.
        self.shared.queue_depth.fetch_add(1, Ordering::Relaxed);
        match sender.try_send(sample) {
            Ok(()) => {}
            Err(TrySendError::Full(_)) => {
                self.shared.queue_depth.fetch_sub(1, Ordering::Relaxed);
                self.shared.dropped_samples.fetch_add(1, Ordering::Relaxed);
            }
            Err(TrySendError::Disconnected(_)) => {
                self.shared.queue_depth.fetch_sub(1, Ordering::Relaxed);
            }
        }
    }

    /// Current published snapshot plus live queue diagnostics.
    pub fn snapshot(&self) -> Value {
        let mut snapshot = self.shared.published.lock().unwrap().clone();
        if let Value::Object(map) = &mut snapshot {
            map.insert(
                "queue_depth".to_string(),
                json!(self.shared.queue_depth.load(Ordering::Relaxed)),
            );
            map.insert(
                "dropped_samples".to_string(),
                json!(self.shared.dropped_samples.load(Ordering::Relaxed)),
            );
            map.insert(
                "consumer_running".to_string(),
                json!(self.shared.consumer_running.load(Ordering::Acquire)),
            );
            map.insert(
                "consumer_failures".to_string(),
                json!(self.shared.consumer_failures.load(Ordering::Relaxed)),
            );
            map.insert(
                "last_consumer_failure".to_string(),
                json!(*self.shared.last_consumer_failure.lock().unwrap()),
            );
            map.insert(
                "processed_samples".to_string(),
                json!(self.shared.processed_samples.load(Ordering::Relaxed)),
            );
            map.insert(
                "last_processed_at_ms".to_string(),
                optional_ms(self.shared.last_processed_at_ms.load(Ordering::Relaxed)),
            );
            map.insert(
                "last_published_bucket_ms".to_string(),
                optional_ms(self.shared.last_published_bucket_ms.load(Ordering::Relaxed)),
            );
            map.insert(
                "published_snapshot_count".to_string(),
                json!(self.shared.published_snapshot_count.load(Ordering::Relaxed)),
            );
        }
        snapshot
    }
}

impl Default for Metrics {
    fn default() -> Self {
        Self::new()
    }
}

impl Drop for Metrics {
    fn drop(&mut self) {
        self.stop();
    }
}

impl Shared {
    fn new() -> Self {
        Self {
            published: Mutex::new(empty_snapshot()),
            queue_depth: AtomicUsize::new(0),
            dropped_samples: AtomicU64::new(0),
            consumer_running: AtomicBool::new(false),
            consumer_failures: AtomicU64::new(0),
            last_consumer_failure: Mutex::new(None),
            processed_samples: AtomicU64::new(0),
            last_processed_at_ms: AtomicI64::new(0),
            last_published_bucket_ms: AtomicI64::new(0),
            published_snapshot_count: AtomicU64::new(0),
        }
    }
}

fn optional_ms(value: i64) -> Value {
    if value == 0 {
        Value::Null
    } else {
        json!(value)
    }
}

fn empty_snapshot() -> Value {
    json!({
        "interval_ms": BUCKET_INTERVAL_MS,
        "retention_ms": RETENTION_MS,
        "buckets": [],
    })
}

fn consume(receiver: Receiver<Sample>, shared: Arc<Shared>) {
    let mut aggregator = Aggregator::new();
    loop {
        match receiver.recv_timeout(POLL_TIMEOUT) {
            Ok(sample) => {
                shared.queue_depth.fetch_sub(1, Ordering::Relaxed);
                aggregator.add(sample);
                let mut drained = 1;
                while drained < CONSUMER_BATCH_SIZE {
                    match receiver.try_recv() {
                        Ok(sample) => {
                            shared.queue_depth.fetch_sub(1, Ordering::Relaxed);
                            aggregator.add(sample);
                            drained += 1;
                        }
                        Err(_) => break,
                    }
                }
                let now = clock::now_ms();
                aggregator.publish_if_due(now);
                shared
                    .processed_samples
                    .store(aggregator.processed_samples, Ordering::Relaxed);
                shared.last_processed_at_ms.store(now, Ordering::Relaxed);
                shared.publish(&aggregator);
            }
            Err(RecvTimeoutError::Timeout) => {
                aggregator.publish_if_due(clock::now_ms());
                shared.publish(&aggregator);
            }
            Err(RecvTimeoutError::Disconnected) => break,
        }
    }
    while let Ok(sample) = receiver.try_recv() {
        shared.queue_depth.fetch_sub(1, Ordering::Relaxed);
        aggregator.add(sample);
    }
    aggregator.publish_if_due(clock::now_ms());
    shared
        .processed_samples
        .store(aggregator.processed_samples, Ordering::Relaxed);
    shared.publish(&aggregator);
    shared.consumer_running.store(false, Ordering::Release);
}

impl Shared {
    fn publish(&self, aggregator: &Aggregator) {
        // Copying five minutes of buckets after every batch costs more CPU than
        // the whole simulation, and they only change once per interval.
        if self.published_snapshot_count.load(Ordering::Relaxed)
            == aggregator.published_snapshot_count
        {
            return;
        }
        *self.published.lock().unwrap() = aggregator.published_snapshot.clone();
        self.published_snapshot_count
            .store(aggregator.published_snapshot_count, Ordering::Relaxed);
        self.last_published_bucket_ms
            .store(aggregator.last_published_bucket_ms, Ordering::Relaxed);
    }
}

struct Stats {
    count: u64,
    total_duration_nanos: u64,
    min_duration_nanos: u64,
    max_duration_nanos: u64,
    error_count: u64,
    error_types: BTreeMap<&'static str, u64>,
}

impl Default for Stats {
    fn default() -> Self {
        Self {
            count: 0,
            total_duration_nanos: 0,
            min_duration_nanos: u64::MAX,
            max_duration_nanos: 0,
            error_count: 0,
            error_types: BTreeMap::new(),
        }
    }
}

impl Stats {
    fn add(&mut self, sample: &Sample) {
        self.count += 1;
        self.total_duration_nanos += sample.duration_nanos;
        self.min_duration_nanos = self.min_duration_nanos.min(sample.duration_nanos);
        self.max_duration_nanos = self.max_duration_nanos.max(sample.duration_nanos);
        if let Some(error_type) = sample.error_type {
            self.error_count += 1;
            *self.error_types.entry(error_type).or_insert(0) += 1;
        }
    }

    fn to_json(&self) -> Value {
        let count = self.count;
        json!({
            "count": count,
            "total_duration_ms": nanos_to_ms(self.total_duration_nanos),
            "average_duration_ms": if count == 0 {
                0.0
            } else {
                nanos_to_ms(self.total_duration_nanos) / count as f64
            },
            "min_duration_ms": if count == 0 {
                0.0
            } else {
                nanos_to_ms(self.min_duration_nanos)
            },
            "max_duration_ms": nanos_to_ms(self.max_duration_nanos),
            "error_count": self.error_count,
            "error_rate": if count == 0 {
                0.0
            } else {
                self.error_count as f64 / count as f64
            },
            "error_types": self.error_types,
        })
    }
}

fn nanos_to_ms(nanos: u64) -> f64 {
    nanos as f64 / 1_000_000.0
}

struct Bucket {
    start_ms: i64,
    overall: Stats,
    event_types: BTreeMap<&'static str, Stats>,
}

impl Bucket {
    fn new(start_ms: i64) -> Self {
        Self {
            start_ms,
            overall: Stats::default(),
            event_types: BTreeMap::new(),
        }
    }

    fn add(&mut self, sample: &Sample) {
        self.overall.add(sample);
        self.event_types
            .entry(sample.event_type)
            .or_default()
            .add(sample);
    }

    fn to_json(&self) -> Value {
        let mut object = serde_json::Map::new();
        object.insert("start_ms".to_string(), json!(self.start_ms));
        object.insert("overall".to_string(), self.overall.to_json());
        let event_types: serde_json::Map<String, Value> = self
            .event_types
            .iter()
            .map(|(name, stats)| ((*name).to_string(), stats.to_json()))
            .collect();
        object.insert("event_types".to_string(), Value::Object(event_types));
        Value::Object(object)
    }
}

fn bucket_start(completed_at_ms: i64) -> i64 {
    completed_at_ms.div_euclid(BUCKET_INTERVAL_MS) * BUCKET_INTERVAL_MS
}

struct Aggregator {
    pending: BTreeMap<i64, Bucket>,
    completed: VecDeque<Bucket>,
    last_published_boundary_ms: Option<i64>,
    last_published_bucket_ms: i64,
    published_snapshot: Value,
    published_snapshot_count: u64,
    processed_samples: u64,
}

impl Aggregator {
    fn new() -> Self {
        Self {
            pending: BTreeMap::new(),
            completed: VecDeque::new(),
            last_published_boundary_ms: None,
            last_published_bucket_ms: 0,
            published_snapshot: empty_snapshot(),
            published_snapshot_count: 0,
            processed_samples: 0,
        }
    }

    fn add(&mut self, sample: Sample) {
        self.processed_samples += 1;
        let start = bucket_start(sample.completed_at_ms);
        self.pending
            .entry(start)
            .or_insert_with(|| Bucket::new(start))
            .add(&sample);
    }

    fn publish_if_due(&mut self, now_ms: i64) {
        let current = bucket_start(now_ms);
        if let Some(last) = self.last_published_boundary_ms
            && current <= last
        {
            return;
        }
        let ready: Vec<i64> = self
            .pending
            .keys()
            .copied()
            .filter(|start| *start < current)
            .collect();
        for start in ready {
            if let Some(bucket) = self.pending.remove(&start)
                && start >= now_ms - RETENTION_MS
            {
                self.completed.push_back(bucket);
            }
        }
        let oldest_allowed = current - RETENTION_MS;
        while self
            .completed
            .front()
            .is_some_and(|bucket| bucket.start_ms < oldest_allowed)
        {
            self.completed.pop_front();
        }
        let buckets: Vec<Value> = self.completed.iter().map(Bucket::to_json).collect();
        self.published_snapshot = json!({
            "interval_ms": BUCKET_INTERVAL_MS,
            "retention_ms": RETENTION_MS,
            "buckets": buckets,
        });
        self.published_snapshot_count += 1;
        self.last_published_boundary_ms = Some(current);
        self.last_published_bucket_ms = current;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Instant;

    #[test]
    fn buckets_close_the_previous_second_and_expire_after_retention() {
        let mut aggregator = Aggregator::new();
        aggregator.add(Sample {
            event_type: "tick.tick",
            duration_nanos: 2_000_000,
            error_type: None,
            completed_at_ms: 1_500,
        });
        aggregator.add(Sample {
            event_type: "tick.tick",
            duration_nanos: 4_000_000,
            error_type: Some("error"),
            completed_at_ms: 1_600,
        });
        aggregator.publish_if_due(2_000);
        let buckets = aggregator.published_snapshot["buckets"].as_array().unwrap();
        assert_eq!(buckets.len(), 1);
        let bucket = &buckets[0];
        assert_eq!(bucket["start_ms"], 1_000);
        assert_eq!(bucket["overall"]["count"], 2);
        assert_eq!(bucket["overall"]["total_duration_ms"], 6.0);
        assert_eq!(bucket["overall"]["error_count"], 1);
        assert_eq!(bucket["overall"]["error_rate"], 0.5);
        assert_eq!(bucket["event_types"]["tick.tick"]["min_duration_ms"], 2.0);
        assert_eq!(bucket["event_types"]["tick.tick"]["max_duration_ms"], 4.0);
        assert_eq!(
            bucket["event_types"]["tick.tick"]["error_types"]["error"],
            1
        );

        aggregator.publish_if_due(1_000 + RETENTION_MS + 1_000);
        let buckets = aggregator.published_snapshot["buckets"].as_array().unwrap();
        assert!(buckets.is_empty());
    }

    #[test]
    fn only_one_publish_per_second_boundary() {
        let mut aggregator = Aggregator::new();
        aggregator.publish_if_due(1_000);
        assert_eq!(aggregator.published_snapshot_count, 1);
        aggregator.publish_if_due(1_500);
        assert_eq!(aggregator.published_snapshot_count, 1);
        aggregator.publish_if_due(2_000);
        assert_eq!(aggregator.published_snapshot_count, 2);
    }

    #[test]
    fn disabled_metrics_record_nothing() {
        let metrics = Metrics::disabled();
        assert!(!metrics.is_enabled());
        metrics.report("tick.tick", Duration::from_millis(1), None);
        let snapshot = metrics.snapshot();
        assert_eq!(snapshot["queue_depth"], 0);
        assert_eq!(snapshot["processed_samples"], 0);
        assert_eq!(snapshot["consumer_running"], false);
        assert!(snapshot["last_processed_at_ms"].is_null());
        assert!(snapshot["last_published_bucket_ms"].is_null());
    }

    #[test]
    fn live_metrics_process_and_publish_buckets() {
        let metrics = Metrics::new();
        metrics.start();
        metrics.report("tick.tick", Duration::from_millis(3), None);
        let deadline = Instant::now() + Duration::from_secs(3);
        loop {
            let snapshot = metrics.snapshot();
            if snapshot["processed_samples"] == 1
                && snapshot["buckets"]
                    .as_array()
                    .is_some_and(|buckets| !buckets.is_empty())
            {
                let bucket = &snapshot["buckets"][0];
                assert_eq!(bucket["event_types"]["tick.tick"]["count"], 1);
                break;
            }
            assert!(Instant::now() < deadline, "metrics did not publish in time");
            std::thread::sleep(Duration::from_millis(20));
        }
        metrics.stop();
        assert!(!metrics.is_enabled());
    }
}
