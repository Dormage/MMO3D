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
/// How far back the activity charts can look.
const HISTORY_SECONDS: i64 = 3600;
/// Longer windows are averaged down to this many points.
const HISTORY_POINTS: i64 = 300;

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

/// Everything that passed the sockets within one second.
#[derive(Default)]
struct Second {
    at: i64,
    incoming: u64,
    incoming_bytes: u64,
    outgoing: u64,
    outgoing_bytes: u64,
}

#[derive(Default)]
struct Inner {
    incoming: HashMap<MessageType, TypeStats>,
    outgoing: HashMap<MessageType, TypeStats>,
    log: VecDeque<LogEntry>,
    /// Oldest first. Seconds without traffic have no entry.
    history: VecDeque<Second>,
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
        self.count_second(direction, bytes as u64, at_ms.div_euclid(1000));
    }

    fn count_second(&mut self, direction: Direction, bytes: u64, at: i64) {
        // A clock that steps back keeps counting in the newest second.
        if self.history.back().is_none_or(|last| last.at < at) {
            self.history.push_back(Second {
                at,
                ..Second::default()
            });
            while self
                .history
                .front()
                .is_some_and(|first| first.at < at - HISTORY_SECONDS - HISTORY_POINTS)
            {
                self.history.pop_front();
            }
        }
        let Some(second) = self.history.back_mut() else {
            return;
        };
        match direction {
            Direction::Incoming => {
                second.incoming += 1;
                second.incoming_bytes += bytes;
            }
            Direction::Outgoing => {
                second.outgoing += 1;
                second.outgoing_bytes += bytes;
            }
        }
    }

    /// Rates per second over the last `seconds`, up to the last full step.
    /// Steps start at multiples of their length, so a point never changes
    /// while the window moves on. Points from before `started` are null.
    fn history(&self, seconds: i64, now_ms: i64, started_ms: i64) -> Value {
        let seconds = seconds.clamp(10, HISTORY_SECONDS);
        let step = (seconds + HISTORY_POINTS - 1) / HISTORY_POINTS;
        let end = now_ms.div_euclid(1000).div_euclid(step) * step;
        let count = seconds / step;
        let start = end - count * step;
        let mut sums = vec![[0u64; 4]; count as usize];
        for second in &self.history {
            if second.at >= start && second.at < end {
                let sum = &mut sums[((second.at - start) / step) as usize];
                sum[0] += second.incoming;
                sum[1] += second.outgoing;
                sum[2] += second.incoming_bytes;
                sum[3] += second.outgoing_bytes;
            }
        }
        let known = started_ms.div_euclid(1000);
        let series = |index: usize| -> Vec<Value> {
            sums.iter()
                .enumerate()
                .map(|(i, sum)| {
                    if start + (i as i64 + 1) * step <= known {
                        Value::Null
                    } else {
                        json!(sum[index] as f64 / step as f64)
                    }
                })
                .collect()
        };
        json!({
            "seconds": seconds,
            "step": step,
            "start_ms": start * 1000,
            "messages": {"in": series(0), "out": series(1)},
            "bytes": {"in": series(2), "out": series(3)},
        })
    }
}

pub(super) struct NetworkTelemetry {
    inner: Mutex<Inner>,
    started_ms: i64,
}

impl Default for NetworkTelemetry {
    fn default() -> Self {
        Self {
            inner: Mutex::new(Inner::default()),
            started_ms: clock::now_ms(),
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

    /// Messages and bytes per second for the activity charts.
    pub(super) fn history(&self, seconds: i64) -> Value {
        let inner = self
            .inner
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        inner.history(seconds, clock::now_ms(), self.started_ms)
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
    fn history_slides_with_time_and_averages_long_windows() {
        let mut inner = Inner::default();
        let mut send = |direction, bytes, at_ms| {
            inner.record(
                direction,
                ConnId(1),
                MessageType::EntityMove,
                bytes,
                1,
                at_ms,
            );
        };
        for at_ms in [100_000, 100_900, 103_000] {
            send(Direction::Incoming, 10, at_ms);
        }
        send(Direction::Outgoing, 50, 103_500);
        // The clock stepped back. The message still counts, in second 103.
        send(Direction::Outgoing, 50, 90_000);

        // Second 104 is not over yet, so the window ends before it.
        let ten = inner.history(10, 104_200, 97_000);
        assert_eq!(ten["start_ms"], 94_000);
        assert_eq!(
            ten["messages"]["in"],
            json!([null, null, null, 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 1.0])
        );
        assert_eq!(ten["bytes"]["out"][9], json!(100.0));
        let later = inner.history(10, 105_200, 97_000);
        assert_eq!(later["messages"]["in"][5], json!(2.0));

        let hour = inner.history(999_999, 108_000, 0);
        assert_eq!(
            (hour["seconds"].as_i64(), hour["step"].as_i64()),
            (Some(3600), Some(12))
        );
        let messages = hour["messages"]["in"].as_array().unwrap();
        assert_eq!(messages.len(), 300);
        assert_eq!(messages[299], json!(3.0 / 12.0));
    }

    #[test]
    fn history_forgets_what_no_window_can_show() {
        let mut inner = Inner::default();
        for second in 0..2 * HISTORY_SECONDS {
            inner.count_second(Direction::Incoming, 1, second);
        }
        assert!(inner.history.len() as i64 <= HISTORY_SECONDS + HISTORY_POINTS + 1);
        let hour = inner.history(HISTORY_SECONDS, 2 * HISTORY_SECONDS * 1000, 0);
        let bytes = hour["bytes"]["in"].as_array().unwrap();
        assert!(bytes.iter().all(|value| *value == json!(1.0)));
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
