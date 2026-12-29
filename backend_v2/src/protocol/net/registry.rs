//! Outbound packet routing for live connections.
//!
//! The network tasks register a channel on accept and remove it on close. The
//! simulation thread only ever talks to this registry, never to a socket.

use std::collections::HashMap;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant};

use serde_json::{Map, Value};
use tokio::sync::Notify;
use tokio::sync::mpsc::UnboundedSender;

use crate::ids::ConnId;
use crate::protocol::MessageType;
#[cfg(test)]
use crate::protocol::Packet;
use crate::protocol::messages::EncodedMessage;

use super::telemetry::NetworkTelemetry;

#[derive(Debug)]
pub enum Outbound {
    Message {
        message_type: MessageType,
        bytes: Vec<u8>,
    },
    Ping(Vec<u8>),
    Close,
}

#[derive(Default)]
struct NetworkStats {
    queued_at: Option<Instant>,
    dequeued_at: Option<Instant>,
    sent_at: Option<Instant>,
    sent_id: Option<u64>,
    received: Option<Instant>,
    rtt: Option<f64>,
    queue_ms: Option<f64>,
    write_ms: Option<f64>,
    jitter: f64,
    outstanding: bool,
}

impl NetworkStats {
    fn matches_probe(&self, payload: &[u8]) -> bool {
        if !self.outstanding || payload.len() != 8 {
            return false;
        }
        let echo = u64::from_be_bytes(payload.try_into().unwrap_or([0; 8]));
        Some(echo) == self.sent_id
    }

    /// The writer took the Ping out of the outbound queue. Measure how long
    /// it waited behind queued snapshots and blocked socket writes.
    fn dequeued(&mut self, payload: &[u8]) {
        if !self.matches_probe(payload) || self.dequeued_at.is_some() {
            return;
        }
        let Some(queued_at) = self.queued_at else {
            return;
        };
        let now = Instant::now();
        self.queue_ms = Some(now.duration_since(queued_at).as_secs_f64() * 1000.0);
        self.dequeued_at = Some(now);
    }

    /// The writer finished sending the Ping. RTT starts here, so it measures
    /// the network and client poll delay, not time spent behind the outbound
    /// backlog.
    fn sent(&mut self, payload: &[u8]) {
        if !self.matches_probe(payload) || self.sent_at.is_some() {
            return;
        }
        let Some(dequeued_at) = self.dequeued_at else {
            return;
        };
        let now = Instant::now();
        self.write_ms = Some(now.duration_since(dequeued_at).as_secs_f64() * 1000.0);
        self.sent_at = Some(now);
    }

    fn pong(&mut self, payload: &[u8]) {
        if !self.matches_probe(payload) {
            return;
        }
        let Some(sent_at) = self.sent_at else {
            return;
        };
        let received = Instant::now();
        let sample = received.duration_since(sent_at).as_secs_f64() * 1000.0;
        if let Some(rtt) = self.rtt {
            self.jitter += ((sample - rtt).abs() - self.jitter) * 0.25;
        }
        self.rtt = Some(sample);
        self.received = Some(received);
        self.outstanding = false;
    }
}

struct ConnectionHandle {
    out: UnboundedSender<Outbound>,
    network: Arc<Mutex<NetworkStats>>,
    queue: Arc<AtomicUsize>,
    closing: Arc<Notify>,
}

pub struct ConnectionRegistry {
    connections: Mutex<HashMap<ConnId, ConnectionHandle>>,
    telemetry: NetworkTelemetry,
}

impl Default for ConnectionRegistry {
    fn default() -> Self {
        Self::new()
    }
}

impl ConnectionRegistry {
    pub fn new() -> Self {
        Self {
            connections: Mutex::new(HashMap::new()),
            telemetry: NetworkTelemetry::default(),
        }
    }

    /// Returns the outbound queue length and the signal that a close was asked for.
    pub fn register(
        &self,
        conn: ConnId,
        out: UnboundedSender<Outbound>,
    ) -> (Arc<AtomicUsize>, Arc<Notify>) {
        let queue = Arc::new(AtomicUsize::new(0));
        let closing = Arc::new(Notify::new());
        self.connections.lock().unwrap().insert(
            conn,
            ConnectionHandle {
                out,
                network: Arc::new(Mutex::new(NetworkStats::default())),
                queue: queue.clone(),
                closing: closing.clone(),
            },
        );
        (queue, closing)
    }

    pub fn remove(&self, conn: ConnId) {
        self.connections.lock().unwrap().remove(&conn);
    }

    /// Queue an encoded message for the writer task. Returns false when the
    /// connection is already closed.
    pub fn send(&self, conn: ConnId, message: EncodedMessage) -> bool {
        let connections = self.connections.lock().unwrap();
        match connections.get(&conn) {
            Some(handle) => {
                handle.queue.fetch_add(1, Ordering::Relaxed);
                if handle
                    .out
                    .send(Outbound::Message {
                        message_type: message.message_type,
                        bytes: message.bytes,
                    })
                    .is_err()
                {
                    handle.queue.fetch_sub(1, Ordering::Relaxed);
                    false
                } else {
                    true
                }
            }
            None => false,
        }
    }

    /// Count a decoded client packet for the admin network overview.
    pub fn record_incoming(
        &self,
        conn: ConnId,
        message_type: MessageType,
        bytes: usize,
        sequence: u16,
    ) {
        self.telemetry.incoming(conn, message_type, bytes, sequence);
    }

    /// Count a packet written to a client socket for the admin network overview.
    pub fn record_outgoing(
        &self,
        conn: ConnId,
        message_type: MessageType,
        bytes: usize,
        sequence: u16,
    ) {
        self.telemetry.outgoing(conn, message_type, bytes, sequence);
    }

    /// Take a snapshot of message counts and the rolling message log.
    pub fn network_snapshot(&self) -> Value {
        self.telemetry.snapshot()
    }

    /// Traffic per second over the last `seconds`, for the activity charts.
    pub fn network_history(&self, seconds: i64) -> Value {
        self.telemetry.history(seconds)
    }

    /// Record a client Pong for the outstanding navigation probe.
    pub fn pong(&self, conn: ConnId, payload: &[u8]) {
        let network = self
            .connections
            .lock()
            .unwrap()
            .get(&conn)
            .map(|handle| handle.network.clone());
        if let Some(network) = network {
            network.lock().unwrap().pong(payload);
        }
    }

    /// Record that the connection writer took a Ping out of the queue.
    pub fn ping_dequeued(&self, conn: ConnId, payload: &[u8]) {
        let network = self
            .connections
            .lock()
            .unwrap()
            .get(&conn)
            .map(|handle| handle.network.clone());
        if let Some(network) = network {
            network.lock().unwrap().dequeued(payload);
        }
    }

    /// Record that the connection writer finished sending a Ping.
    pub fn ping_sent(&self, conn: ConnId, payload: &[u8]) {
        let network = self
            .connections
            .lock()
            .unwrap()
            .get(&conn)
            .map(|handle| handle.network.clone());
        if let Some(network) = network {
            network.lock().unwrap().sent(payload);
        }
    }

    /// Java `WebSocketClientConnection.sampleNetwork`: copy available RTT
    /// metrics into a dashboard row and schedule a new eight byte probe when
    /// one is due.
    pub fn sample_network(&self, conn: ConnId, row: &mut Map<String, Value>) {
        let handle = self.connections.lock().unwrap().get(&conn).map(|handle| {
            (
                handle.out.clone(),
                handle.network.clone(),
                handle.queue.clone(),
            )
        });
        let Some((out, network, queue)) = handle else {
            row.insert("ws_buffered".to_string(), Value::Bool(false));
            row.insert("outbound_queue".to_string(), Value::from(0));
            return;
        };
        let queued = queue.load(Ordering::Relaxed);
        let mut stats = network.lock().unwrap();
        let now = Instant::now();
        if let Some(rtt) = stats.rtt {
            row.insert("rtt_ms".to_string(), Value::from(rtt.round() as i64));
            row.insert(
                "jitter_ms".to_string(),
                Value::from(stats.jitter.round() as i64),
            );
            if let Some(received) = stats.received {
                row.insert(
                    "sample_age_ms".to_string(),
                    Value::from(now.duration_since(received).as_millis() as i64),
                );
            }
        }
        if let Some(queue_ms) = stats.queue_ms {
            row.insert("queue_ms".to_string(), Value::from(queue_ms.round() as i64));
        }
        if let Some(write_ms) = stats.write_ms {
            row.insert("write_ms".to_string(), Value::from(write_ms.round() as i64));
        }
        row.insert("ws_buffered".to_string(), Value::Bool(queued > 0));
        row.insert("outbound_queue".to_string(), Value::from(queued as i64));
        let wait = if stats.outstanding {
            Duration::from_secs(5)
        } else {
            Duration::from_secs(1)
        };
        if stats
            .queued_at
            .is_some_and(|queued_at| now.duration_since(queued_at) < wait)
        {
            return;
        }
        let sent = monotonic_nanos();
        let payload = sent.to_be_bytes().to_vec();
        stats.queued_at = Some(now);
        stats.dequeued_at = None;
        stats.sent_at = None;
        stats.sent_id = Some(sent);
        stats.outstanding = true;
        queue.fetch_add(1, Ordering::Relaxed);
        if out.send(Outbound::Ping(payload)).is_err() {
            queue.fetch_sub(1, Ordering::Relaxed);
            stats.outstanding = false;
        }
    }

    /// Ask the writer task to close the socket. The connection stays
    /// registered until the task reports the close event.
    pub fn disconnect(&self, conn: ConnId) {
        let connections = self.connections.lock().unwrap();
        if let Some(handle) = connections.get(&conn) {
            handle.queue.fetch_add(1, Ordering::Relaxed);
            if handle.out.send(Outbound::Close).is_err() {
                handle.queue.fetch_sub(1, Ordering::Relaxed);
            }
            handle.closing.notify_one();
        }
    }

    pub fn len(&self) -> usize {
        self.connections.lock().unwrap().len()
    }

    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }
}

/// Monotonic nanosecond timestamp used as the opaque eight byte ping echo.
fn monotonic_nanos() -> u64 {
    static START: OnceLock<Instant> = OnceLock::new();
    (START.get_or_init(Instant::now).elapsed().as_nanos() as u64).wrapping_add(1)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::protocol::MessageType;

    fn message(message_type: MessageType) -> EncodedMessage {
        EncodedMessage {
            message_type,
            bytes: Vec::new(),
        }
    }

    #[test]
    fn routes_messages_and_close_requests() {
        let registry = ConnectionRegistry::new();
        let (out, mut input) = tokio::sync::mpsc::unbounded_channel();
        let conn = ConnId(7);
        let (queue, _) = registry.register(conn, out);
        assert!(registry.send(conn, message(MessageType::Pong)));
        assert_eq!(queue.load(std::sync::atomic::Ordering::Relaxed), 1);
        assert!(matches!(
            input.try_recv().unwrap(),
            Outbound::Message {
                message_type: MessageType::Pong,
                ..
            }
        ));
        queue.fetch_sub(1, std::sync::atomic::Ordering::Relaxed);
        assert_eq!(queue.load(std::sync::atomic::Ordering::Relaxed), 0);
        registry.disconnect(conn);
        assert_eq!(queue.load(std::sync::atomic::Ordering::Relaxed), 1);
        assert!(matches!(input.try_recv().unwrap(), Outbound::Close));
        queue.fetch_sub(1, std::sync::atomic::Ordering::Relaxed);
        registry.remove(conn);
        assert!(!registry.send(conn, message(MessageType::Pong)));
        assert!(registry.is_empty());
    }

    #[test]
    fn samples_rtt_only_for_the_outstanding_probe() {
        let registry = ConnectionRegistry::new();
        let (out, mut input) = tokio::sync::mpsc::unbounded_channel();
        let conn = ConnId(9);
        let (queue, _) = registry.register(conn, out);
        let mut row = Map::new();
        registry.sample_network(conn, &mut row);
        assert_eq!(row.get("ws_buffered"), Some(&Value::Bool(false)));
        assert_eq!(row.get("outbound_queue").and_then(Value::as_i64), Some(0));
        assert!(!row.contains_key("rtt_ms"));
        let payload = match input.try_recv().unwrap() {
            Outbound::Ping(payload) => payload,
            other => panic!("expected a ping, got {other:?}"),
        };
        registry.pong(conn, &[0; 8]);
        registry.pong(conn, &payload);
        registry.sample_network(conn, &mut row);
        assert_eq!(row.get("ws_buffered"), Some(&Value::Bool(true)));
        assert_eq!(row.get("outbound_queue").and_then(Value::as_i64), Some(1));
        assert!(!row.contains_key("rtt_ms"));
        registry.ping_dequeued(conn, &payload);
        registry.ping_sent(conn, &payload);
        queue.fetch_sub(1, std::sync::atomic::Ordering::Relaxed);
        registry.pong(conn, &payload);
        registry.sample_network(conn, &mut row);
        assert!(row.get("rtt_ms").and_then(Value::as_i64).is_some());
        assert_eq!(row.get("jitter_ms").and_then(Value::as_i64), Some(0));
        assert!(row.get("sample_age_ms").and_then(Value::as_i64).is_some());
        assert!(row.get("queue_ms").and_then(Value::as_i64).is_some());
        assert!(row.get("write_ms").and_then(Value::as_i64).is_some());
        assert_eq!(row.get("ws_buffered"), Some(&Value::Bool(false)));
        assert_eq!(row.get("outbound_queue").and_then(Value::as_i64), Some(0));
    }

    #[test]
    fn reports_outbound_backlog_and_queue_delay() {
        let registry = ConnectionRegistry::new();
        let (out, mut input) = tokio::sync::mpsc::unbounded_channel();
        let conn = ConnId(11);
        let (queue, _) = registry.register(conn, out);
        assert!(registry.send(conn, message(MessageType::Pong)));
        let mut row = Map::new();
        registry.sample_network(conn, &mut row);
        assert_eq!(row.get("ws_buffered"), Some(&Value::Bool(true)));
        assert_eq!(row.get("outbound_queue").and_then(Value::as_i64), Some(1));
        assert!(matches!(
            input.try_recv().unwrap(),
            Outbound::Message { .. }
        ));
        queue.fetch_sub(1, std::sync::atomic::Ordering::Relaxed);
        let payload = match input.try_recv().unwrap() {
            Outbound::Ping(payload) => payload,
            other => panic!("expected a ping, got {other:?}"),
        };
        queue.fetch_sub(1, std::sync::atomic::Ordering::Relaxed);
        std::thread::sleep(Duration::from_millis(5));
        registry.ping_dequeued(conn, &payload);
        registry.ping_sent(conn, &payload);
        registry.pong(conn, &payload);
        let mut row = Map::new();
        registry.sample_network(conn, &mut row);
        assert!(
            row.get("queue_ms")
                .and_then(Value::as_i64)
                .is_some_and(|ms| ms >= 0)
        );
        assert!(row.get("write_ms").and_then(Value::as_i64).is_some());
    }
}

#[cfg(test)]
impl Outbound {
    /// Decode an outbound message for test assertions.
    pub(crate) fn into_packet(self) -> Packet {
        match self {
            Self::Message { bytes, .. } => {
                crate::protocol::codec::decode(&bytes).expect("outbound message decodes")
            }
            Self::Ping(_) | Self::Close => panic!("expected a message packet"),
        }
    }
}
