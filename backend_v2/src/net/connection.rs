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

use crate::events::{ConnectionEvent, Event, from_client_packet};
use crate::ids::ConnId;
use crate::net::registry::{ConnectionRegistry, Outbound};
use crate::protocol;
use crate::sim::SimHandle;

static NEXT_CONNECTION_ID: AtomicU64 = AtomicU64::new(1);

pub async fn run(
    stream: TcpStream,
    sim: SimHandle,
    registry: Arc<ConnectionRegistry>,
) -> anyhow::Result<()> {
    let _ = stream.set_nodelay(true);
    let mut ws_config = WebSocketConfig::default();
    ws_config.max_message_size = Some(protocol::MAX_LENGTH);
    ws_config.max_frame_size = Some(protocol::MAX_LENGTH);
    let ws = tokio_tungstenite::accept_async_with_config(stream, Some(ws_config)).await?;
    let (mut sink, mut source) = ws.split();

    let conn = ConnId(NEXT_CONNECTION_ID.fetch_add(1, Ordering::Relaxed));
    let (out, mut outbound) = tokio::sync::mpsc::unbounded_channel();
    registry.register(conn, out);
    sim.send(Event::Connection(ConnectionEvent::Opened { conn }));

    loop {
        tokio::select! {
            outgoing = outbound.recv() => {
                match outgoing {
                    Some(Outbound::Packet(packet)) => {
                        match protocol::encode(&packet) {
                            Ok(bytes) => {
                                if let Err(error) = sink.send(Message::Binary(bytes.into())).await {
                                    eprintln!("[net] connection {}: send failed: {error}", conn.0);
                                    break;
                                }
                            }
                            Err(error) => {
                                eprintln!("[net] connection {}: encode failed: {error}", conn.0);
                            }
                        }
                    }
                    Some(Outbound::Ping(payload)) => {
                        match sink.send(Message::Ping(payload.into())).await {
                            Ok(()) => {
                                if let Err(error) = sink.flush().await {
                                    eprintln!("[net] connection {}: ping flush failed: {error}", conn.0);
                                    break;
                                }
                            }
                            Err(error) => {
                                eprintln!("[net] connection {}: ping failed: {error}", conn.0);
                                break;
                            }
                        }
                    }
                    Some(Outbound::Close) => {
                        let _ = sink.close().await;
                        break;
                    }
                    None => break,
                }
            }
            incoming = source.next() => {
                match incoming {
                    Some(Ok(Message::Binary(bytes))) => {
                        match protocol::decode(bytes.as_ref()) {
                            Ok(packet) => sim.send(from_client_packet(conn, packet)),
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
