//! Runs admin-owned bots. Each one is an ordinary client with its own
//! connection; see `docs/bots.md`.

mod chat;
mod client;
mod crafter;
mod gatherer;
mod gear;
mod guide;
mod hunter;
mod market;
mod orders;
mod party;
mod persona;
mod trade;
mod trader;
mod wire;
mod worker;

use std::collections::BTreeMap;
use std::sync::{Arc, Mutex};
use std::time::Duration;

use anyhow::{Context, Result, bail};
use rand::Rng;
use tokio::task::JoinHandle;

use client::Client;
use orders::Order;
use persona::Persona;
use worker::{Settings, Worker};

const USAGE: &str = "usage: bots --key-file FILE [--server ws://127.0.0.1:8088] \
[--dashboard 127.0.0.1:9090] [--names NAME[,NAME...] [--kind wood|ore|essence|craft|trade] [--map MAP]] [--carry MIN-MAX]
Without --names the bots are managed on the dashboard's Bots page.";

/// Region names in the order of their network codes, starting at 1.
const REGIONS: [&str; 10] = [
    "town",
    "wetlands",
    "island",
    "graveyard",
    "desert",
    "ruins2",
    "pines",
    "sobioor",
    "dragon_lair",
    "cave2",
];
/// What the bots call those places when they talk.
const PLACES: [&str; 10] = [
    "Greenmarch",
    "the Hollow Mire",
    "the Flying Islands",
    "Palegrave",
    "the Ashkari Bazaar",
    "Tollhaven",
    "Riverpine",
    "Sobioor",
    "the dragon's lair",
    "the Lantern Deep",
];
/// How often to ask for new orders.
const SYNC: Duration = Duration::from_secs(3);
/// Bots of a new group arrive spread over this many seconds.
const ARRIVAL: f64 = 25.0;

/// What a bot is doing, for the dashboard.
pub type Activity = Arc<Mutex<String>>;

struct Options {
    server: String,
    dashboard: String,
    key: String,
    names: Vec<String>,
    kind: String,
    map: String,
    /// How much to bring home, instead of each bot's own habit.
    carry: Option<(i32, i32)>,
}

fn options(args: impl Iterator<Item = String>) -> Result<Options> {
    let mut server = "ws://127.0.0.1:8088".to_string();
    let mut dashboard = "127.0.0.1:9090".to_string();
    let mut kind = "wood".to_string();
    let mut map = "town".to_string();
    let (mut key, mut names, mut carry) = (None, Vec::new(), None);
    let mut args = args;
    while let Some(flag) = args.next() {
        let value = args
            .next()
            .with_context(|| format!("{flag} needs a value"))?;
        match flag.as_str() {
            "--server" => server = value,
            "--dashboard" => dashboard = value,
            "--kind" => kind = value,
            "--map" => map = value,
            "--key-file" => {
                let text =
                    std::fs::read_to_string(&value).with_context(|| format!("reading {value}"))?;
                key = Some(text.trim().to_string());
            }
            "--names" => names = value.split(',').map(str::to_string).collect(),
            "--carry" => {
                let (low, high) = value.split_once('-').context("--carry needs MIN-MAX")?;
                let range = (low.parse()?, high.parse()?);
                if range.0 < 1 || range.0 > range.1 {
                    bail!("--carry needs MIN-MAX");
                }
                carry = Some(range);
            }
            _ => bail!("unknown option {flag}\n{USAGE}"),
        }
    }
    Ok(Options {
        server,
        dashboard,
        key: key.context(USAGE)?,
        names,
        kind,
        map,
        carry,
    })
}

pub fn region_code(name: &str) -> Option<u8> {
    let index = REGIONS.iter().position(|region| *region == name)?;
    Some(index as u8 + 1)
}

/// Keep one bot in the game, reconnecting with growing pauses.
async fn live(order: Order, options: Arc<Options>, activity: Activity) {
    let name = order.name;
    let tell = |text: String| {
        println!("[{name}] {text}");
        *activity.lock().unwrap() = text;
    };
    let (Some(map), Some(home), Some(trade)) = (
        region_code(&order.region),
        region_code(&order.home),
        trade::find(&order.kind),
    ) else {
        // The dashboard is newer than this program.
        tell("does not know this work, update the bot program".to_string());
        return;
    };
    let persona = Persona::new(&name);
    let settings = Settings {
        trade,
        map,
        home,
        carry: options.carry,
    };
    let mut wait = 5;
    loop {
        match Client::join(&options.server, &options.key, &name, persona.look).await {
            Ok(client) => {
                tell("entered the world".to_string());
                wait = 5;
                let mut bot = Worker::new(&name, &persona, client, settings, activity.clone());
                let error = bot.run().await;
                tell(format!("lost the connection: {error:#}"));
            }
            Err(error) => tell(format!("could not join: {error:#}")),
        }
        tokio::time::sleep(Duration::from_secs(wait)).await;
        wait = (wait * 2).min(60);
    }
}

struct Running {
    order: Order,
    activity: Activity,
    task: JoinHandle<()>,
}

/// Bots that are playing, by name.
#[derive(Default)]
struct Crew(BTreeMap<String, Running>);

impl Crew {
    /// Start, stop and move bots until the crew matches the orders.
    fn follow(&mut self, orders: Vec<Order>, start: impl Fn(Order, Activity) -> JoinHandle<()>) {
        self.0.retain(|name, running| {
            let wanted = orders.contains(&running.order);
            if !wanted {
                running.task.abort();
                println!("[{name}] was called back");
            }
            wanted
        });
        for order in orders {
            if self.0.contains_key(&order.name) {
                continue;
            }
            let activity = Activity::default();
            let running = Running {
                order: order.clone(),
                activity: activity.clone(),
                task: start(order.clone(), activity),
            };
            self.0.insert(order.name, running);
        }
    }

    fn activity(&self) -> BTreeMap<String, String> {
        self.0
            .iter()
            .map(|(name, running)| (name.clone(), running.activity.lock().unwrap().clone()))
            .collect()
    }
}

/// Follow the dashboard. While it does not answer, the bots carry on.
async fn managed(options: Arc<Options>) {
    let mut crew = Crew::default();
    let mut trouble = String::new();
    loop {
        match orders::sync(&options.dashboard, &options.key, &crew.activity()).await {
            Ok(orders) => {
                if !std::mem::take(&mut trouble).is_empty() {
                    println!("the dashboard answers again");
                }
                crew.follow(orders, |order, activity| {
                    let options = options.clone();
                    let delay = rand::rng().random_range(0.0..ARRIVAL);
                    *activity.lock().unwrap() = "is about to join".to_string();
                    tokio::spawn(async move {
                        tokio::time::sleep(Duration::from_secs_f64(delay)).await;
                        live(order, options, activity).await;
                    })
                });
            }
            Err(error) => {
                let text = format!("{error:#}");
                if text != trouble {
                    println!("cannot reach the dashboard: {text}");
                    trouble = text;
                }
            }
        }
        tokio::time::sleep(SYNC).await;
    }
}

#[tokio::main]
async fn main() -> Result<()> {
    let options = Arc::new(options(std::env::args().skip(1))?);
    tokio::spawn(guide::follow(options.dashboard.clone()));
    if options.names.is_empty() {
        tokio::spawn(managed(options.clone()));
    }
    for name in &options.names {
        let order = Order {
            name: name.clone(),
            kind: options.kind.clone(),
            region: options.map.clone(),
            home: "town".to_string(),
        };
        tokio::spawn(live(order, options.clone(), Activity::default()));
    }
    let mut stop = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())?;
    tokio::select! {
        result = tokio::signal::ctrl_c() => result?,
        _ = stop.recv() => {}
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn order(name: &str, region: &str) -> Order {
        Order {
            name: name.to_string(),
            kind: "wood".to_string(),
            region: region.to_string(),
            home: "town".to_string(),
        }
    }

    #[tokio::test]
    async fn the_crew_follows_the_orders() {
        let started = Mutex::new(Vec::new());
        let start = |order: Order, _: Activity| {
            started.lock().unwrap().push(order.name);
            tokio::spawn(std::future::pending())
        };
        let mut crew = Crew::default();
        crew.follow(vec![order("Ana", "town"), order("Bor", "town")], start);
        crew.follow(vec![order("Ana", "town"), order("Bor", "town")], start);
        // Bor is sent to another map, Ana is stopped.
        crew.follow(vec![order("Bor", "island")], start);
        assert_eq!(*started.lock().unwrap(), ["Ana", "Bor", "Bor"]);
        assert_eq!(crew.activity().len(), 1);
        crew.follow(Vec::new(), start);
        assert!(crew.0.is_empty());
    }

    #[test]
    fn region_codes_start_at_one() {
        assert_eq!(region_code("town"), Some(1));
        assert_eq!(region_code("sobioor"), Some(8));
        assert_eq!(region_code("moon"), None);
    }
}
