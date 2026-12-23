//! Transport-level message counters for the admin network overview.
//!
//! The network tasks record decoded client packets and packets written to a
//! socket. The simulation thread does not read or write this data. The admin
//! server takes a point-in-time snapshot under the telemetry lock.

use std::collections::{HashMap, VecDeque};
use std::sync::Mutex;

use serde_json::{Value, json};

use crate::clock;
use crate::ids::ConnId;
use crate::protocol::MessageType;

const LOG_LIMIT: usize = 200;

#[derive(Clone, Copy)]
enum Direction {
    Incoming,
    Outgoing,
}

impl Direction {
    fn key(&self) -> &'static str {
        match self {
            Self::Incoming => "in",
            Self::Outgoing => "out",
        }
    }
}

#[derive(Default)]
struct TypeStats {
    count: u64,
    bytes: u64,
    last_bytes: usize,
    last_ms: i64,
    last_conn: u64,
    last_sequence: u16,
}

struct LogEntry {
    at_ms: i64,
    direction: Direction,
    conn: ConnId,
    message_type: MessageType,
    bytes: usize,
    sequence: u16,
}

#[derive(Default)]
struct Inner {
    incoming: HashMap<MessageType, TypeStats>,
    outgoing: HashMap<MessageType, TypeStats>,
    log: VecDeque<LogEntry>,
}

impl Inner {
    fn record(
        &mut self,
        direction: Direction,
        conn: ConnId,
        message_type: MessageType,
        bytes: usize,
        sequence: u16,
        at_ms: i64,
    ) {
        let stats = match direction {
            Direction::Incoming => self.incoming.entry(message_type).or_default(),
            Direction::Outgoing => self.outgoing.entry(message_type).or_default(),
        };
        stats.count += 1;
        stats.bytes += bytes as u64;
        stats.last_bytes = bytes;
        stats.last_ms = at_ms;
        stats.last_conn = conn.0;
        stats.last_sequence = sequence;
        self.log.push_front(LogEntry {
            at_ms,
            direction,
            conn,
            message_type,
            bytes,
            sequence,
        });
        if self.log.len() > LOG_LIMIT {
            self.log.pop_back();
        }
    }
}

pub(super) struct NetworkTelemetry {
    inner: Mutex<Inner>,
}

impl Default for NetworkTelemetry {
    fn default() -> Self {
        Self {
            inner: Mutex::new(Inner::default()),
        }
    }
}

impl NetworkTelemetry {
    pub(super) fn incoming(
        &self,
        conn: ConnId,
        message_type: MessageType,
        bytes: usize,
        sequence: u16,
    ) {
        self.record(Direction::Incoming, conn, message_type, bytes, sequence);
    }

    pub(super) fn outgoing(
        &self,
        conn: ConnId,
        message_type: MessageType,
        bytes: usize,
        sequence: u16,
    ) {
        self.record(Direction::Outgoing, conn, message_type, bytes, sequence);
    }

    fn record(
        &self,
        direction: Direction,
        conn: ConnId,
        message_type: MessageType,
        bytes: usize,
        sequence: u16,
    ) {
        let at_ms = clock::now_ms();
        let mut inner = self
            .inner
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        inner.record(direction, conn, message_type, bytes, sequence, at_ms);
    }

    pub(super) fn snapshot(&self) -> Value {
        let inner = self
            .inner
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        let log: Vec<Value> = inner.log.iter().map(log_entry_snapshot).collect();
        json!({
            "incoming": direction_snapshot(&inner.incoming),
            "outgoing": direction_snapshot(&inner.outgoing),
            "log": log,
            "log_limit": LOG_LIMIT,
        })
    }
}

fn direction_snapshot(stats: &HashMap<MessageType, TypeStats>) -> Value {
    let mut rows: Vec<(&MessageType, &TypeStats)> = stats.iter().collect();
    rows.sort_by(|(left_type, left), (right_type, right)| {
        right
            .count
            .cmp(&left.count)
            .then_with(|| left_type.value().cmp(&right_type.value()))
    });
    let total_count: u64 = stats.values().map(|item| item.count).sum();
    let total_bytes: u64 = stats.values().map(|item| item.bytes).sum();
    let messages: Vec<Value> = rows
        .into_iter()
        .map(|(message_type, stats)| {
            json!({
                "message": format!("{message_type:?}"),
                "code": message_type.value(),
                "count": stats.count,
                "bytes": stats.bytes,
                "avg_bytes": stats.bytes as f64 / stats.count as f64,
                "last_bytes": stats.last_bytes,
                "last_ms": stats.last_ms,
                "last_conn": stats.last_conn,
                "last_sequence": stats.last_sequence,
            })
        })
        .collect();
    json!({
        "messages": messages,
        "total_count": total_count,
        "total_bytes": total_bytes,
    })
}

fn log_entry_snapshot(entry: &LogEntry) -> Value {
    json!({
        "at_ms": entry.at_ms,
        "direction": entry.direction.key(),
        "conn": entry.conn.0,
        "message": format!("{:?}", entry.message_type),
        "code": entry.message_type.value(),
        "bytes": entry.bytes,
        "sequence": entry.sequence,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn aggregates_packets_by_direction_and_type() {
        let telemetry = NetworkTelemetry::default();
        telemetry.incoming(ConnId(4), MessageType::MoveToRequest, 40, 1);
        telemetry.incoming(ConnId(4), MessageType::MoveToRequest, 60, 2);
        telemetry.outgoing(ConnId(4), MessageType::EntityMove, 100, 3);
        telemetry.outgoing(ConnId(4), MessageType::EntityMove, 120, 4);
        telemetry.outgoing(ConnId(4), MessageType::GoldUpdate, 16, 5);

        let snapshot = telemetry.snapshot();
        let incoming = snapshot["incoming"]["messages"].as_array().unwrap();
        assert_eq!(incoming.len(), 1);
        assert_eq!(incoming[0]["message"].as_str(), Some("MoveToRequest"));
        assert_eq!(incoming[0]["count"].as_u64(), Some(2));
        assert_eq!(incoming[0]["bytes"].as_u64(), Some(100));
        assert_eq!(incoming[0]["avg_bytes"].as_f64(), Some(50.0));
        assert_eq!(incoming[0]["last_bytes"].as_u64(), Some(60));
        assert_eq!(incoming[0]["last_sequence"].as_u64(), Some(2));
        assert_eq!(snapshot["incoming"]["total_count"].as_u64(), Some(2));
        assert_eq!(snapshot["incoming"]["total_bytes"].as_u64(), Some(100));

        let outgoing = snapshot["outgoing"]["messages"].as_array().unwrap();
        assert_eq!(outgoing.len(), 2);
        assert_eq!(outgoing[0]["message"].as_str(), Some("EntityMove"));
        assert_eq!(outgoing[0]["count"].as_u64(), Some(2));
        assert_eq!(outgoing[0]["bytes"].as_u64(), Some(220));
        assert_eq!(outgoing[0]["avg_bytes"].as_f64(), Some(110.0));
        assert_eq!(outgoing[1]["message"].as_str(), Some("GoldUpdate"));
        assert_eq!(snapshot["outgoing"]["total_count"].as_u64(), Some(3));
        assert_eq!(snapshot["outgoing"]["total_bytes"].as_u64(), Some(236));

        let log = snapshot["log"].as_array().unwrap();
        assert_eq!(log.len(), 5);
        assert_eq!(log[0]["message"].as_str(), Some("GoldUpdate"));
        assert_eq!(log[0]["direction"].as_str(), Some("out"));
        assert_eq!(log[0]["conn"].as_u64(), Some(4));
        assert_eq!(log[0]["sequence"].as_u64(), Some(5));
        assert_eq!(log[4]["message"].as_str(), Some("MoveToRequest"));
    }

    #[test]
    fn rolling_log_keeps_the_newest_entries() {
        let telemetry = NetworkTelemetry::default();
        for sequence in 0..(LOG_LIMIT as u16 + 5) {
            telemetry.incoming(ConnId(1), MessageType::MoveToRequest, 32, sequence);
        }

        let snapshot = telemetry.snapshot();
        let log = snapshot["log"].as_array().unwrap();
        assert_eq!(log.len(), LOG_LIMIT);
        assert_eq!(
            log.first().unwrap()["sequence"].as_u64(),
            Some(LOG_LIMIT as u64 + 4)
        );
        assert_eq!(log.last().unwrap()["sequence"].as_u64(), Some(5));
        assert_eq!(
            snapshot["incoming"]["total_count"].as_u64(),
            Some(LOG_LIMIT as u64 + 5)
        );
    }
}
