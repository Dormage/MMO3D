//! Outbound packet routing for live connections.
//!
//! The network tasks register a channel on accept and remove it on close. The
//! simulation thread only ever talks to this registry, never to a socket.

use std::collections::HashMap;
use std::sync::{Mutex, OnceLock};
use std::time::{Duration, Instant};

use serde_json::{Map, Value};
use tokio::sync::mpsc::UnboundedSender;

use crate::ids::ConnId;
use crate::protocol::MessageType;
use crate::protocol::messages::EncodedMessage;
#[cfg(test)]
use crate::protocol::Packet;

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
    sent_at: Option<Instant>,
    sent_id: Option<u64>,
    received: Option<Instant>,
    rtt: Option<f64>,
    jitter: f64,
    outstanding: bool,
}

impl NetworkStats {
    fn pong(&mut self, payload: &[u8]) {
        if !self.outstanding || payload.len() != 8 {
            return;
        }
        let echo = u64::from_be_bytes(payload.try_into().unwrap_or([0; 8]));
        if Some(echo) != self.sent_id {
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
    network: std::sync::Arc<Mutex<NetworkStats>>,
}

pub struct ConnectionRegistry {
    connections: Mutex<HashMap<ConnId, ConnectionHandle>>,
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
        }
    }

    pub fn register(&self, conn: ConnId, out: UnboundedSender<Outbound>) {
        self.connections.lock().unwrap().insert(
            conn,
            ConnectionHandle {
                out,
                network: std::sync::Arc::new(Mutex::new(NetworkStats::default())),
            },
        );
    }

    pub fn remove(&self, conn: ConnId) {
        self.connections.lock().unwrap().remove(&conn);
    }

    /// Queue an encoded message for the writer task. Returns false when the
    /// connection is already closed.
    pub fn send(&self, conn: ConnId, message: EncodedMessage) -> bool {
        let connections = self.connections.lock().unwrap();
        match connections.get(&conn) {
            Some(handle) => handle
                .out
                .send(Outbound::Message {
                    message_type: message.message_type,
                    bytes: message.bytes,
                })
                .is_ok(),
            None => false,
        }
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

    /// Java `WebSocketClientConnection.sampleNetwork`: copy available RTT
    /// metrics into a dashboard row and schedule a new eight byte probe when
    /// one is due.
    pub fn sample_network(&self, conn: ConnId, row: &mut Map<String, Value>) {
        let handle = self
            .connections
            .lock()
            .unwrap()
            .get(&conn)
            .map(|handle| (handle.out.clone(), handle.network.clone()));
        let Some((out, network)) = handle else {
            row.insert("ws_buffered".to_string(), Value::Bool(false));
            return;
        };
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
        // tokio-tungstenite does not expose Java's inbound buffered-data flag.
        row.insert("ws_buffered".to_string(), Value::Bool(false));
        let wait = if stats.outstanding {
            Duration::from_secs(5)
        } else {
            Duration::from_secs(1)
        };
        if stats
            .sent_at
            .is_some_and(|sent_at| now.duration_since(sent_at) < wait)
        {
            return;
        }
        let sent = monotonic_nanos();
        let payload = sent.to_be_bytes().to_vec();
        stats.sent_at = Some(now);
        stats.sent_id = Some(sent);
        stats.outstanding = true;
        if out.send(Outbound::Ping(payload)).is_err() {
            stats.outstanding = false;
        }
    }

    /// Ask the writer task to close the socket. The connection stays
    /// registered until the task reports the close event.
    pub fn disconnect(&self, conn: ConnId) {
        let connections = self.connections.lock().unwrap();
        if let Some(handle) = connections.get(&conn) {
            let _ = handle.out.send(Outbound::Close);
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
        registry.register(conn, out);
        assert!(registry.send(conn, message(MessageType::Pong)));
        assert!(matches!(
            input.try_recv().unwrap(),
            Outbound::Message {
                message_type: MessageType::Pong,
                ..
            }
        ));
        registry.disconnect(conn);
        assert!(matches!(input.try_recv().unwrap(), Outbound::Close));
        registry.remove(conn);
        assert!(!registry.send(conn, message(MessageType::Pong)));
        assert!(registry.is_empty());
    }

    #[test]
    fn samples_rtt_only_for_the_outstanding_probe() {
        let registry = ConnectionRegistry::new();
        let (out, mut input) = tokio::sync::mpsc::unbounded_channel();
        let conn = ConnId(9);
        registry.register(conn, out);
        let mut row = Map::new();
        registry.sample_network(conn, &mut row);
        assert_eq!(row.get("ws_buffered"), Some(&Value::Bool(false)));
        assert!(!row.contains_key("rtt_ms"));
        let payload = match input.try_recv().unwrap() {
            Outbound::Ping(payload) => payload,
            other => panic!("expected a ping, got {other:?}"),
        };
        registry.pong(conn, &[0; 8]);
        registry.sample_network(conn, &mut row);
        assert!(!row.contains_key("rtt_ms"));
        registry.pong(conn, &payload);
        registry.sample_network(conn, &mut row);
        assert!(row.get("rtt_ms").and_then(Value::as_i64).is_some());
        assert_eq!(row.get("jitter_ms").and_then(Value::as_i64), Some(0));
        assert!(row.get("sample_age_ms").and_then(Value::as_i64).is_some());
    }
}

#[cfg(test)]
impl Outbound {
    /// Decode an outbound message for test assertions.
    pub(crate) fn into_packet(self) -> Packet {
        match self {
            Self::Message { bytes, .. } => crate::protocol::codec::decode(&bytes)
                .expect("outbound message decodes"),
            Self::Ping(_) | Self::Close => panic!("expected a message packet"),
        }
    }
}
