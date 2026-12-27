//! One WebSocket connection: handshake, frame decoding, and outbound writes.
//!
//! Malformed client frames are logged and dropped without closing the socket,
//! matching the Java server. Text frames are ignored.

use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};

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

pub async fn run(
    stream: TcpStream,
    sim: SimHandle,
    registry: Arc<ConnectionRegistry>,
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
    let outbound_queue = registry.register(conn, out);
    sim.send(Event::Connection(ConnectionEvent::Opened { conn, local }));

    loop {
        tokio::select! {
            outgoing = outbound.recv() => {
                match outgoing {
                    Some(Outbound::Message {
                        message_type,
                        bytes,
                    }) => {
                        let length = bytes.len();
                        let sequence = packet_sequence(&bytes);
                        if let Err(error) = sink.send(Message::Binary(bytes.into())).await {
                            eprintln!("[net] connection {}: send failed: {error}", conn.0);
                            outbound_queue.fetch_sub(1, Ordering::Relaxed);
                            break;
                        }
                        outbound_queue.fetch_sub(1, Ordering::Relaxed);
                        registry.record_outgoing(conn, message_type, length, sequence);
                    }
                    Some(Outbound::Ping(payload)) => {
                        registry.ping_dequeued(conn, &payload);
                        match sink.send(Message::Ping(payload.clone().into())).await {
                            Ok(()) => {
                                if let Err(error) = sink.flush().await {
                                    eprintln!("[net] connection {}: ping flush failed: {error}", conn.0);
                                    outbound_queue.fetch_sub(1, Ordering::Relaxed);
                                    break;
                                }
                                registry.ping_sent(conn, &payload);
                                outbound_queue.fetch_sub(1, Ordering::Relaxed);
                            }
                            Err(error) => {
                                eprintln!("[net] connection {}: ping failed: {error}", conn.0);
                                outbound_queue.fetch_sub(1, Ordering::Relaxed);
                                break;
                            }
                        }
                    }
                    Some(Outbound::Close) => {
                        let _ = sink.close().await;
                        outbound_queue.fetch_sub(1, Ordering::Relaxed);
                        break;
                    }
                    None => break,
                }
            }
            incoming = source.next() => {
                match incoming {
                    Some(Ok(Message::Binary(bytes))) => {
                        match crate::protocol::codec::decode(bytes.as_ref()) {
                            Ok(packet) => {
                                let sequence = packet.sequence;
                                let message_type = packet.message_type;
                                registry.record_incoming(
                                    conn,
                                    message_type,
                                    bytes.len(),
                                    sequence,
                                );
                                sim.send(from_client_packet(conn, packet));
                            }
                            Err(error) => {
                                eprintln!("[net] connection {}: dropped malformed frame: {error}", conn.0);
                            }
                        }
                    }
                    Some(Ok(Message::Text(_))) => {}
                    Some(Ok(Message::Ping(_))) => {
                        // tungstenite queues the matching pong; flushing sends it.
                        let _ = sink.flush().await;
                    }
                    Some(Ok(Message::Pong(payload))) => {
                        registry.pong(conn, payload.as_ref());
                    }
                    Some(Ok(Message::Close(_))) | None => break,
                    Some(Ok(Message::Frame(_))) => {}
                    Some(Err(error)) => {
                        eprintln!("[net] connection {}: receive failed: {error}", conn.0);
                        break;
                    }
                }
            }
        }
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
    use super::packet_sequence;

    #[test]
    fn reads_sequence_from_packet_header() {
        let mut bytes = vec![0; 8];
        bytes[2..4].copy_from_slice(&42_u16.to_be_bytes());
        assert_eq!(packet_sequence(&bytes), 42);
        assert_eq!(packet_sequence(&[]), 0);
    }
}
