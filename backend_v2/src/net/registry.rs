//! Outbound packet routing for live connections.
//!
//! The network tasks register a channel on accept and remove it on close. The
//! simulation thread only ever talks to this registry, never to a socket.

use std::collections::HashMap;
use std::sync::Mutex;

use tokio::sync::mpsc::UnboundedSender;

use crate::ids::ConnId;
use crate::protocol::Packet;

#[derive(Debug)]
pub enum Outbound {
    Packet(Packet),
    Close,
}

struct ConnectionHandle {
    out: UnboundedSender<Outbound>,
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
        self.connections
            .lock()
            .unwrap()
            .insert(conn, ConnectionHandle { out });
    }

    pub fn remove(&self, conn: ConnId) {
        self.connections.lock().unwrap().remove(&conn);
    }

    /// Queue a packet for the writer task. Returns false when the connection
    /// is already closed.
    pub fn send(&self, conn: ConnId, packet: Packet) -> bool {
        let connections = self.connections.lock().unwrap();
        match connections.get(&conn) {
            Some(handle) => handle.out.send(Outbound::Packet(packet)).is_ok(),
            None => false,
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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::protocol::MessageType;

    #[test]
    fn routes_packets_and_close_requests() {
        let registry = ConnectionRegistry::new();
        let (out, mut input) = tokio::sync::mpsc::unbounded_channel();
        let conn = ConnId(7);
        registry.register(conn, out);
        assert!(registry.send(conn, Packet::empty(1, MessageType::Pong)));
        assert!(matches!(input.try_recv().unwrap(), Outbound::Packet(_)));
        registry.disconnect(conn);
        assert!(matches!(input.try_recv().unwrap(), Outbound::Close));
        registry.remove(conn);
        assert!(!registry.send(conn, Packet::empty(2, MessageType::Pong)));
        assert!(registry.is_empty());
    }
}
