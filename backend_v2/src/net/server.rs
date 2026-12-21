//! WebSocket listener. Each accepted socket gets its own task.

use std::sync::Arc;
use std::time::Duration;

use tokio::net::TcpListener;

use crate::net::connection;
use crate::net::registry::ConnectionRegistry;
use crate::sim::SimHandle;

pub async fn serve(listener: TcpListener, sim: SimHandle, registry: Arc<ConnectionRegistry>) {
    loop {
        match listener.accept().await {
            Ok((stream, peer)) => {
                let sim = sim.clone();
                let registry = Arc::clone(&registry);
                tokio::spawn(async move {
                    if let Err(error) = connection::run(stream, sim, registry).await {
                        eprintln!("[net] connection from {peer} failed: {error:#}");
                    }
                });
            }
            Err(error) => {
                eprintln!("[net] accept failed: {error}");
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        }
    }
}
