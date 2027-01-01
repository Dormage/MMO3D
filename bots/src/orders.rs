//! Asks the dashboard which bots should be playing, and tells it what each
//! one is doing.

use std::collections::BTreeMap;
use std::time::Duration;

use anyhow::{Context, Result, bail};
use serde::Deserialize;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpStream;
use tokio::time::timeout;

/// One bot the admin wants in the game.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Order {
    pub name: String,
    /// What it does for a living.
    pub kind: String,
    /// Map it works on.
    pub region: String,
    /// Town it shops and sells in.
    pub home: String,
}

#[derive(Deserialize)]
struct Orders {
    bots: Vec<Order>,
}

/// Report to the dashboard and fetch the current orders.
pub async fn sync(
    dashboard: &str,
    key: &str,
    activity: &BTreeMap<String, String>,
) -> Result<Vec<Order>> {
    let body = serde_json::to_string(activity)?;
    let request = format!(
        "POST /api/bots/sync HTTP/1.0\r\nHost: {dashboard}\r\n\
         Authorization: Bearer {key}\r\nContent-Type: application/json\r\n\
         Content-Length: {}\r\n\r\n{body}",
        body.len()
    );
    orders(&ask(dashboard, &request).await?)
}

/// Read something public from the dashboard.
pub async fn get(dashboard: &str, path: &str) -> Result<String> {
    let request = format!("GET {path} HTTP/1.0\r\nHost: {dashboard}\r\n\r\n");
    let answer = ask(dashboard, &request).await?;
    Ok(content(&answer)?.to_string())
}

async fn ask(dashboard: &str, request: &str) -> Result<String> {
    timeout(Duration::from_secs(10), async {
        let mut stream = TcpStream::connect(dashboard).await?;
        stream.write_all(request.as_bytes()).await?;
        let mut answer = String::new();
        stream.read_to_string(&mut answer).await?;
        anyhow::Ok(answer)
    })
    .await
    .context("no answer")?
}

/// HTTP/1.0 keeps the answer simple: headers, an empty line, then the body.
fn content(answer: &str) -> Result<&str> {
    let (head, body) = answer.split_once("\r\n\r\n").context("unreadable answer")?;
    let status = head.split_whitespace().nth(1).unwrap_or("");
    match status {
        "200" => Ok(body),
        "403" => bail!("the server does not accept this bot key"),
        _ => bail!("the dashboard answered {status}"),
    }
}

fn orders(answer: &str) -> Result<Vec<Order>> {
    Ok(serde_json::from_str::<Orders>(content(answer)?)?.bots)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_orders_and_refusals() {
        let body = r#"{"bots":[{"name":"Alder","kind":"wood","region":"island","home":"town"}]}"#;
        let answer = format!("HTTP/1.0 200 OK\r\ncontent-type: a\r\n\r\n{body}");
        let bots = orders(&answer).unwrap();
        assert_eq!(bots[0].region, "island");
        assert!(orders("HTTP/1.0 403 Forbidden\r\n\r\n{}").is_err());
        assert!(orders("").is_err());
    }
}
