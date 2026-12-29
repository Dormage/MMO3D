//! One WebSocket connection: handshake, frame decoding, and outbound writes.
//!
//! Malformed client frames are logged and dropped without closing the socket,
//! matching the Java server. Text frames are ignored.

use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use futures_util::{SinkExt, StreamExt};
use tokio::net::TcpStream;
use tokio_tungstenite::tungstenite::Message;
use tokio_tungstenite::tungstenite::protocol::WebSocketConfig;

use super::registry::{ConnectionRegistry, Outbound};
use crate::events::{ConnectionEvent, Event};
use crate::ids::ConnId;
use crate::protocol::from_packet::from_client_packet;
use crate::sim::SimHandle;

static NEXT_CONNECTION_ID: AtomicU64 = AtomicU64::new(1);

/// How long a connection may take before the server gives up on it.
#[derive(Clone, Copy)]
struct Limits {
    ping: Duration,
    /// Long enough for a slow computer that stops answering while it loads a map.
    silence: Duration,
    close: Duration,
}

const LIMITS: Limits = Limits {
    ping: Duration::from_secs(5),
    silence: Duration::from_secs(45),
    close: Duration::from_secs(2),
};

pub async fn run(
    stream: TcpStream,
    sim: SimHandle,
    registry: Arc<ConnectionRegistry>,
) -> anyhow::Result<()> {
    run_with(stream, sim, registry, LIMITS).await
}

async fn run_with(
    stream: TcpStream,
    sim: SimHandle,
    registry: Arc<ConnectionRegistry>,
    limits: Limits,
) -> anyhow::Result<()> {
    let _ = stream.set_nodelay(true);
    let peer = stream.peer_addr()?.ip();
    let local = peer.is_loopback() || peer == stream.local_addr()?.ip();
    let mut ws_config = WebSocketConfig::default();
    ws_config.max_message_size = Some(crate::protocol::packet::MAX_LENGTH);
    ws_config.max_frame_size = Some(crate::protocol::packet::MAX_LENGTH);
    let ws = tokio_tungstenite::accept_async_with_config(stream, Some(ws_config)).await?;
    let (mut sink, mut source) = ws.split();

    let conn = ConnId(NEXT_CONNECTION_ID.fetch_add(1, Ordering::Relaxed));
    let (out, mut outbound) = tokio::sync::mpsc::unbounded_channel();
    let (outbound_queue, closing) = registry.register(conn, out);
    sim.send(Event::Connection(ConnectionEvent::Opened { conn, local }));

    let writer = async {
        let mut ping = tokio::time::interval(limits.ping);
        loop {
            let outgoing = tokio::select! {
                outgoing = outbound.recv() => outgoing,
                // Keeps a quiet but healthy link talking, so silence means it is dead.
                _ = ping.tick() => {
                    if sink.send(Message::Ping(Vec::new().into())).await.is_err() {
                        break;
                    }
                    continue;
                }
            };
            match outgoing {
                Some(Outbound::Message {
                    message_type,
                    bytes,
                }) => {
                    let length = bytes.len();
                    let sequence = packet_sequence(&bytes);
                    let sent = sink.send(Message::Binary(bytes.into())).await;
                    outbound_queue.fetch_sub(1, Ordering::Relaxed);
                    if let Err(error) = sent {
                        eprintln!("[net] connection {}: send failed: {error}", conn.0);
                        break;
                    }
                    registry.record_outgoing(conn, message_type, length, sequence);
                }
                Some(Outbound::Ping(payload)) => {
                    registry.ping_dequeued(conn, &payload);
                    let sent = sink.send(Message::Ping(payload.clone().into())).await;
                    outbound_queue.fetch_sub(1, Ordering::Relaxed);
                    if let Err(error) = sent {
                        eprintln!("[net] connection {}: ping failed: {error}", conn.0);
                        break;
                    }
                    registry.ping_sent(conn, &payload);
                }
                Some(Outbound::Close) => {
                    let _ = sink.close().await;
                    outbound_queue.fetch_sub(1, Ordering::Relaxed);
                    break;
                }
                None => break,
            }
        }
    };
    // Reads on its own, so a stuck write cannot hide that the client is gone.
    let reader = async {
        loop {
            let Ok(incoming) = tokio::time::timeout(limits.silence, source.next()).await else {
                eprintln!("[net] connection {}: no answer, dropped", conn.0);
                break;
            };
            match incoming {
                Some(Ok(Message::Binary(bytes))) => {
                    match crate::protocol::codec::decode(bytes.as_ref()) {
                        Ok(packet) => {
                            registry.record_incoming(
                                conn,
                                packet.message_type,
                                bytes.len(),
                                packet.sequence,
                            );
                            sim.send(from_client_packet(conn, packet));
                        }
                        Err(error) => {
                            eprintln!(
                                "[net] connection {}: dropped malformed frame: {error}",
                                conn.0
                            );
                        }
                    }
                }
                Some(Ok(Message::Pong(payload))) => registry.pong(conn, payload.as_ref()),
                // tungstenite answers a client's ping with the next read or write.
                Some(Ok(Message::Text(_) | Message::Ping(_) | Message::Frame(_))) => {}
                Some(Ok(Message::Close(_))) | None => break,
                Some(Err(error)) => {
                    eprintln!("[net] connection {}: receive failed: {error}", conn.0);
                    break;
                }
            }
        }
    };
    // A close request waits behind queued packets. A dead link never takes those.
    let forced = async {
        closing.notified().await;
        tokio::time::sleep(limits.close).await;
    };
    tokio::select! {
        () = writer => {}
        () = reader => {}
        () = forced => {}
    }

    registry.remove(conn);
    sim.send(Event::Connection(ConnectionEvent::Closed { conn }));
    Ok(())
}

fn packet_sequence(bytes: &[u8]) -> u16 {
    bytes
        .get(2..4)
        .map(|slice| u16::from_be_bytes([slice[0], slice[1]]))
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;
    use std::time::Duration;

    use futures_util::StreamExt;
    use tokio::net::{TcpListener, TcpStream};

    use super::{ConnectionRegistry, Limits, packet_sequence, run_with};
    use crate::ids::ConnId;
    use crate::protocol::MessageType;
    use crate::protocol::messages::EncodedMessage;

    type Client = tokio_tungstenite::WebSocketStream<TcpStream>;

    /// A client connected over a real socket to a server task.
    async fn link(
        limits: Limits,
    ) -> (
        Client,
        tokio::task::JoinHandle<()>,
        Arc<ConnectionRegistry>,
        ConnId,
    ) {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let registry = Arc::new(ConnectionRegistry::new());
        let (events, input) = crate::sim::run::channel();
        let served = registry.clone();
        let task = tokio::spawn(async move {
            let (stream, _) = listener.accept().await.unwrap();
            run_with(stream, events, served, limits).await.unwrap();
        });
        let stream = TcpStream::connect(address).await.unwrap();
        let (client, _) = tokio_tungstenite::client_async(format!("ws://{address}"), stream)
            .await
            .unwrap();
        let conn = loop {
            if let Ok(crate::sim::SimInput::Event(crate::events::Event::Connection(
                crate::events::ConnectionEvent::Opened { conn, .. },
            ))) = input.try_recv()
            {
                break conn;
            }
            tokio::time::sleep(Duration::from_millis(2)).await;
        };
        std::mem::forget(input);
        (client, task, registry, conn)
    }

    /// More than the socket buffers take, so the writer gets stuck.
    fn flood(registry: &ConnectionRegistry, conn: ConnId) {
        for _ in 0..400 {
            registry.send(
                conn,
                EncodedMessage {
                    message_type: MessageType::Pong,
                    bytes: vec![0; 60_000],
                },
            );
        }
    }

    const fn limits(silence: u64) -> Limits {
        Limits {
            ping: Duration::from_millis(50),
            silence: Duration::from_millis(silence),
            close: Duration::from_millis(100),
        }
    }

    #[tokio::test]
    async fn a_client_that_stops_answering_is_dropped_also_with_a_stuck_write() {
        for stuck in [false, true] {
            let (client, task, registry, conn) = link(limits(400)).await;
            if stuck {
                flood(&registry, conn);
            }
            tokio::time::timeout(Duration::from_secs(5), task)
                .await
                .expect("dead link kept")
                .unwrap();
            assert!(registry.is_empty());
            drop(client);
        }
    }

    #[tokio::test]
    async fn a_quiet_client_that_answers_pings_stays() {
        let (mut client, task, registry, _) = link(limits(400)).await;
        let _ = tokio::time::timeout(Duration::from_millis(1_500), async {
            while client.next().await.is_some() {}
        })
        .await;
        assert!(!task.is_finished());
        assert_eq!(registry.len(), 1);
        client.close(None).await.unwrap();
        while client.next().await.is_some() {}
        tokio::time::timeout(Duration::from_secs(5), task)
            .await
            .unwrap()
            .unwrap();
    }

    #[tokio::test]
    async fn a_close_request_works_behind_a_stuck_write() {
        let (client, task, registry, conn) = link(limits(60_000)).await;
        flood(&registry, conn);
        registry.disconnect(conn);
        tokio::time::timeout(Duration::from_secs(5), task)
            .await
            .expect("stuck link kept")
            .unwrap();
        drop(client);
    }

    #[test]
    fn reads_sequence_from_packet_header() {
        let mut bytes = vec![0; 8];
        bytes[2..4].copy_from_slice(&42_u16.to_be_bytes());
        assert_eq!(packet_sequence(&bytes), 42);
        assert_eq!(packet_sequence(&[]), 0);
    }
}
