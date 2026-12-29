//! The Farmed resources page: what was collected, what is in circulation,
//! how close that is to the most the maps can give, and how the resources
//! compare to what crafting needs.

use std::collections::HashMap;
use std::sync::Arc;
use std::time::Duration;

use axum::extract::{Query, State};
use axum::http::{Method, StatusCode};
use axum::response::Response;
use serde_json::{Value, json};

use super::{AdminState, json_response, method_not_allowed};
use crate::clock;
use crate::content::items::{ItemCatalog, OfferGroup};
use crate::events::Event;
use crate::events::admin::AdminEvent;
use crate::game::services::resource_flow::{BUCKET_MS, Flow, RESOURCES};
use crate::storage::Store;
use crate::storage::resources::Stock;

const HOUR: i64 = 3_600_000;
/// Window and the step of its chart.
const WINDOWS: [(i64, i64); 5] = [
    (HOUR, BUCKET_MS),
    (6 * HOUR, BUCKET_MS),
    (24 * HOUR, 3 * BUCKET_MS),
    (7 * 24 * HOUR, 2 * HOUR),
    (30 * 24 * HOUR, 8 * HOUR),
];
const PLACES: [&str; 4] = ["bag", "bank", "auction", "ground"];

/// How one resource turns into the materials that recipes ask for.
#[derive(Debug, Clone, PartialEq)]
struct Refining {
    raw: String,
    refined: Vec<String>,
    /// Pieces that one log, ore or essence gives on average.
    pieces: f64,
    /// Raw pieces needed to craft every recipe once.
    needed: f64,
}

/// Work back from the recipes. Refining gives all tiers side by side, so the
/// scarcest tier decides how much has to be refined.
fn refining(items: &ItemCatalog) -> Vec<Refining> {
    let rules = items.refinement();
    RESOURCES
        .iter()
        .filter_map(|(_, action)| {
            let station = items.station(action)?;
            let yields: Vec<f64> = (0..station.outputs.len())
                .map(|tier| {
                    let chance: f64 = rules.chances.iter().map(|row| row[tier]).sum();
                    f64::from(rules.amounts[tier]) * chance / rules.chances.len() as f64 / 100.0
                })
                .collect();
            let need = |key: &String| -> i32 {
                items
                    .offers(OfferGroup::Recipes)
                    .values()
                    .filter_map(|recipe| recipe.cost.as_ref()?.get(key))
                    .sum()
            };
            let needed = station
                .outputs
                .iter()
                .zip(&yields)
                .map(|(key, amount)| f64::from(need(key)) / amount)
                .fold(0.0, f64::max);
            Some(Refining {
                raw: station.input.clone(),
                refined: station.outputs.clone(),
                pieces: yields.iter().sum(),
                needed,
            })
        })
        .collect()
}

/// Refined pieces count as the share of a raw piece they came from.
fn raw_total(rules: &Refining, stock: &[Stock]) -> f64 {
    stock
        .iter()
        .map(|row| {
            if row.key == rules.raw {
                row.count as f64
            } else if rules.refined.contains(&row.key) {
                row.count as f64 / rules.pieces
            } else {
                0.0
            }
        })
        .sum()
}

/// Save what is in circulation every five minutes, for the chart.
pub(crate) async fn keep_stock(store: Arc<Store>, items: Arc<ItemCatalog>) {
    loop {
        let (store, items) = (store.clone(), items.clone());
        let saved = tokio::task::spawn_blocking(move || {
            let now = clock::now_ms();
            let stock = store.material_stock(now)?;
            let totals: Vec<(&str, f64)> = RESOURCES
                .iter()
                .zip(refining(&items))
                .map(|((resource, _), rules)| (*resource, raw_total(&rules, &stock)))
                .collect();
            store.record_stock(now - now.rem_euclid(BUCKET_MS), &totals)
        })
        .await;
        match saved {
            Ok(Ok(())) => {}
            Ok(Err(error)) => eprintln!("[resources] saving the circulation: {error:#}"),
            Err(error) => eprintln!("[resources] saving the circulation: {error}"),
        }
        let next = BUCKET_MS - clock::now_ms().rem_euclid(BUCKET_MS);
        tokio::time::sleep(Duration::from_millis(next as u64 + 50)).await;
    }
}

/// `GET /api/resources?hours=24`
pub(super) async fn overview(
    State(state): State<AdminState>,
    Query(params): Query<HashMap<String, String>>,
    method: Method,
) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    let hours: i64 = params
        .get("hours")
        .and_then(|value| value.parse().ok())
        .unwrap_or(24);
    let window = WINDOWS
        .into_iter()
        .find(|(length, _)| *length == hours.saturating_mul(HOUR))
        .unwrap_or(WINDOWS[2]);
    let (sender, receiver) = tokio::sync::oneshot::channel();
    state
        .sim
        .send(Event::Admin(AdminEvent::ResourceCapacity { reply: sender }));
    let capacity = match tokio::time::timeout(Duration::from_secs(6), receiver).await {
        Ok(Ok(Ok(capacity))) => capacity,
        _ => Value::Null,
    };
    let (store, items) = (state.store.clone(), state.catalogs.items.clone());
    let built = tokio::task::spawn_blocking(move || {
        describe(&store, &items, &capacity, window, clock::now_ms())
    })
    .await;
    match built {
        Ok(Ok(value)) => json_response(StatusCode::OK, value),
        failed => {
            if let Ok(Err(error)) = failed {
                eprintln!("[admin] resources: {error:#}");
            }
            json_response(
                StatusCode::INTERNAL_SERVER_ERROR,
                json!({"error": "Dashboard request failed."}),
            )
        }
    }
}

fn describe(
    store: &Store,
    items: &ItemCatalog,
    capacity: &Value,
    (length, step): (i64, i64),
    now: i64,
) -> anyhow::Result<Value> {
    // Steps end on round times, so the window slides one step at a time.
    let end = now - now.rem_euclid(step) + step;
    let start = end - length;
    let steps = (length / step) as usize;
    let flow = store.resource_flow(start)?;
    let history = store.resource_stock(start)?;
    let stock = store.material_stock(now)?;
    let since = store.resources_since()?;
    let counted = now - since.unwrap_or(now).max(start);
    let index = |at: i64| ((at - start) / step) as usize;

    let mut resources = Vec::new();
    for ((key, _), rules) in RESOURCES.iter().zip(refining(items)) {
        let mut total = Flow::default();
        let mut farmed = vec![0; steps];
        for row in flow.iter().filter(|row| row.resource == *key) {
            total.spawned += row.flow.spawned;
            // The arena has no limit to compare with.
            if row.region != "arena" {
                total.finished += row.flow.finished;
            }
            total.farmed += row.flow.farmed;
            farmed[index(row.at_ms)] += row.flow.farmed;
        }
        let mut held: Vec<Option<f64>> = vec![None; steps];
        for (at, _, amount) in history.iter().filter(|(_, resource, _)| resource == key) {
            held[index(*at)] = Some(*amount);
        }
        let current = raw_total(&rules, &stock);
        held[steps - 1] = Some(current);
        let places = |wanted: &dyn Fn(&str) -> bool| -> Value {
            PLACES
                .iter()
                .map(|place| {
                    let count: i64 = stock
                        .iter()
                        .filter(|row| row.place == *place && wanted(&row.key))
                        .map(|row| row.count)
                        .sum();
                    (place.to_string(), json!(count))
                })
                .collect::<serde_json::Map<_, _>>()
                .into()
        };
        let maps: Vec<(&String, &Value)> = capacity
            .as_object()
            .map(|maps| maps.iter().map(|(name, row)| (name, &row[*key])).collect())
            .unwrap_or_default();
        let sum = |field: &str| -> f64 {
            maps.iter()
                .filter_map(|(_, row)| row[field].as_f64())
                .fold(0.0, |all, value| all + value)
        };
        resources.push(json!({
            "key": key,
            "needed": rules.needed,
            "pieces": rules.pieces,
            "spawned": total.spawned,
            "finished": total.finished,
            "farmed": total.farmed,
            "count": sum("count"),
            "per_hour": sum("per_hour"),
            "farmed_steps": farmed,
            "held": current,
            "held_steps": held,
            "raw": places(&|item| item == rules.raw),
            "refined": places(&|item| rules.refined.iter().any(|key| key == item)),
        }));
    }
    let maps: Vec<Value> = crate::content::regions::ALL
        .iter()
        .chain(&["arena"])
        .map(|region| {
            let mut row = serde_json::Map::new();
            row.insert("region".to_string(), json!(region));
            for (key, _) in RESOURCES {
                let mut total = Flow::default();
                for part in flow
                    .iter()
                    .filter(|part| part.resource == key && part.region == *region)
                {
                    total.finished += part.flow.finished;
                    total.farmed += part.flow.farmed;
                }
                row.insert(
                    key.to_string(),
                    json!({
                        "farmed": total.farmed,
                        "finished": total.finished,
                        "count": capacity[region][key]["count"],
                        "per_hour": capacity[region][key]["per_hour"],
                    }),
                );
            }
            Value::Object(row)
        })
        .collect();
    Ok(json!({
        "start_ms": start,
        "step_ms": step,
        "now_ms": now,
        "since_ms": since,
        "counted_ms": counted.max(0),
        "resources": resources,
        "maps": maps,
    }))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::Path;

    fn items() -> ItemCatalog {
        let root = Path::new(env!("CARGO_MANIFEST_DIR"));
        ItemCatalog::load(
            root.join("data/inventory.json"),
            root.join("../data/crafting.json"),
            root.join("../data/equipment.json"),
        )
        .unwrap()
    }

    #[test]
    fn crafting_needs_are_worked_back_to_raw_resources() {
        let rules = refining(&items());
        let raw: Vec<&str> = rules.iter().map(|rule| rule.raw.as_str()).collect();
        assert_eq!(raw, ["wood_log", "ore", "knowledge_essence"]);
        // The top tier is the scarcest: chances of 1.5, 2.5 and 4 percent.
        let costs = [27_360.0, 33_174.0, 28_899.0];
        for (rule, cost) in rules.iter().zip(costs) {
            let share = (1.5 + 2.5 + 4.0) / 300.0;
            assert!((rule.needed - cost / share).abs() < 1.0, "{rule:?}");
            assert!((rule.pieces - 2.1067).abs() < 0.001, "{rule:?}");
        }
    }

    #[test]
    fn the_window_adds_up_what_was_farmed_and_held() {
        let directory = tempfile::tempdir().unwrap();
        let store = Store::open(directory.path().join("test.db")).unwrap();
        let now = 1_000 * HOUR + 60_000;
        let flow = |farmed| Flow {
            spawned: 1,
            finished: 2,
            farmed,
        };
        for (ago, farmed) in [(0, 5), (HOUR / 2, 7), (3 * HOUR, 100)] {
            let at = (now - ago) - (now - ago).rem_euclid(BUCKET_MS);
            let rows = HashMap::from([(("ore", "pines".to_string()), flow(farmed))]);
            store.record_flow(at, &rows).unwrap();
            store.record_stock(at, &[("ore", farmed as f64)]).unwrap();
        }
        let capacity = json!({"pines": {"ore": {"count": 10, "per_hour": 1000.0}}});
        let view = describe(&store, &items(), &capacity, WINDOWS[0], now).unwrap();
        let ore = &view["resources"][1];
        assert_eq!(ore["farmed"], 12);
        assert_eq!(ore["finished"], 4);
        assert_eq!(ore["per_hour"], 1000.0);
        let steps: Vec<i64> = serde_json::from_value(ore["farmed_steps"].clone()).unwrap();
        assert_eq!(steps.len(), 12);
        assert_eq!((steps[11], steps[5], steps.iter().sum::<i64>()), (5, 7, 12));
        assert_eq!(ore["held_steps"][5], 7.0);
        assert_eq!(ore["held_steps"][4], Value::Null);
        assert_eq!(view["maps"][6]["region"], "pines");
        assert_eq!(view["maps"][6]["ore"]["farmed"], 12);
        let longer = describe(&store, &items(), &capacity, WINDOWS[1], now).unwrap();
        assert_eq!(longer["resources"][1]["farmed"], 112);
    }
}
