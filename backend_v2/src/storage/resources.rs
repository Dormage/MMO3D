//! Totals behind the Farmed resources page of the dashboard.

use std::collections::HashMap;

use anyhow::Result;
use rusqlite::params;

use crate::game::services::resource_flow::Flow;
use crate::storage::Store;

/// One resource on one map in one five minute step.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FlowRow {
    pub at_ms: i64,
    pub resource: String,
    pub region: String,
    pub flow: Flow,
}

/// How many of one material lie in one kind of place.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Stock {
    pub key: String,
    pub place: String,
    pub count: i64,
}

impl Store {
    pub fn record_flow(
        &self,
        at_ms: i64,
        rows: &HashMap<(&'static str, String), Flow>,
    ) -> Result<()> {
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        for ((resource, region), flow) in rows {
            transaction.execute(
                "INSERT INTO resource_flow(at_ms,resource,region,spawned,finished,farmed)
                 VALUES(?1,?2,?3,?4,?5,?6)
                 ON CONFLICT(at_ms,resource,region) DO UPDATE SET
                   spawned=spawned+excluded.spawned,
                   finished=finished+excluded.finished,
                   farmed=farmed+excluded.farmed",
                params![
                    at_ms,
                    resource,
                    region,
                    flow.spawned,
                    flow.finished,
                    flow.farmed
                ],
            )?;
        }
        transaction.commit()?;
        Ok(())
    }

    pub fn resource_flow(&self, from_ms: i64) -> Result<Vec<FlowRow>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT at_ms,resource,region,spawned,finished,farmed FROM resource_flow
             WHERE at_ms>=?1 ORDER BY at_ms",
        )?;
        let rows = statement.query_map([from_ms], |row| {
            Ok(FlowRow {
                at_ms: row.get(0)?,
                resource: row.get(1)?,
                region: row.get(2)?,
                flow: Flow {
                    spawned: row.get(3)?,
                    finished: row.get(4)?,
                    farmed: row.get(5)?,
                },
            })
        })?;
        Ok(rows.collect::<rusqlite::Result<_>>()?)
    }

    /// Everything players hold or have on sale: bags, banks, unexpired drops
    /// and open sell orders.
    pub fn material_stock(&self, now_ms: i64) -> Result<Vec<Stock>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT key,place,sum(amount) FROM (
               SELECT e.value->>'key' key,'bag' place,e.value->>'count' amount
                 FROM character_inventory, json_each(snapshot,'$.slots') e
               UNION ALL
               SELECT e.value->>'key','bank',e.value->>'count'
                 FROM character_inventory, json_each(snapshot,'$.vault') e
               UNION ALL
               SELECT e.value->'item'->>'key','ground',e.value->'item'->>'count'
                 FROM character_inventory, json_each(snapshot,'$.drops') e
                 WHERE e.value->>'expires'>?1
               UNION ALL
               SELECT item->>'key','bank',item->>'count' FROM guild_items
               UNION ALL
               SELECT item->>'key','bank',item->>'count' FROM mail
               UNION ALL
               SELECT item_key,'auction',remaining FROM auction_orders
                 WHERE status='OPEN' AND sell=1
             ) WHERE key IS NOT NULL GROUP BY key,place",
        )?;
        let rows = statement.query_map([now_ms], |row| {
            Ok(Stock {
                key: row.get(0)?,
                place: row.get(1)?,
                count: row.get(2)?,
            })
        })?;
        Ok(rows.collect::<rusqlite::Result<_>>()?)
    }

    pub fn record_stock(&self, at_ms: i64, totals: &[(&str, f64)]) -> Result<()> {
        let connection = self.connect()?;
        for (resource, amount) in totals {
            connection.execute(
                "INSERT OR REPLACE INTO resource_stock(at_ms,resource,amount) VALUES(?1,?2,?3)",
                params![at_ms, resource, amount],
            )?;
        }
        Ok(())
    }

    /// Saved totals as time, resource and amount.
    pub fn resource_stock(&self, from_ms: i64) -> Result<Vec<(i64, String, f64)>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT at_ms,resource,amount FROM resource_stock WHERE at_ms>=?1 ORDER BY at_ms",
        )?;
        let rows =
            statement.query_map([from_ms], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)))?;
        Ok(rows.collect::<rusqlite::Result<_>>()?)
    }

    /// When the first totals were saved.
    pub fn resources_since(&self) -> Result<Option<i64>> {
        Ok(self
            .connect()?
            .query_row("SELECT min(at_ms) FROM resource_stock", [], |row| {
                row.get(0)
            })?)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn flow_adds_up_and_stock_covers_every_place() {
        let directory = tempfile::tempdir().unwrap();
        let store = Store::open(directory.path().join("test.db")).unwrap();
        let flow = Flow {
            spawned: 1,
            finished: 2,
            farmed: 5,
        };
        let rows = HashMap::from([(("wood", "pines".to_string()), flow)]);
        store.record_flow(300_000, &rows).unwrap();
        store.record_flow(300_000, &rows).unwrap();
        store.record_flow(600_000, &rows).unwrap();
        let all = store.resource_flow(0).unwrap();
        assert_eq!(all.len(), 2);
        assert_eq!(all[0].flow.farmed, 10);
        assert_eq!(store.resource_flow(300_001).unwrap().len(), 1);

        let account = store.authenticate("Holder", "secret", true, false).unwrap();
        let hero = store.list(account).unwrap()[0].id;
        let bag = r#"{"slots":{"0":{"key":"ore","count":4},"1":{"key":"ore","count":3}},
            "vault":{"0":{"key":"wood_log","count":9}},
            "drops":{"1":{"expires":50,"item":{"key":"ore","count":7}},
                     "2":{"expires":150,"item":{"key":"ore","count":2}},
                     "3":{"expires":150,"gold":5}}}"#;
        store.inventory(hero, bag).unwrap();
        store
            .connect()
            .unwrap()
            .execute(
                "INSERT INTO auction_orders(owner,item_key,tier,sell,remaining,price,uid,definition)
                 VALUES(?1,'ore',1,1,6,5,0,1),(?1,'ore',1,0,60,5,0,1)",
                [hero],
            )
            .unwrap();
        let mut stock: Vec<_> = store
            .material_stock(100)
            .unwrap()
            .into_iter()
            .map(|row| (row.key, row.place, row.count))
            .collect();
        stock.sort();
        let expected = [
            ("ore", "auction", 6),
            ("ore", "bag", 7),
            ("ore", "ground", 2),
            ("wood_log", "bank", 9),
        ]
        .map(|(key, place, count)| (key.to_string(), place.to_string(), count));
        assert_eq!(stock, expected);

        assert_eq!(store.resources_since().unwrap(), None);
        store.record_stock(600_000, &[("ore", 9.5)]).unwrap();
        assert_eq!(store.resources_since().unwrap(), Some(600_000));
        let saved = store.resource_stock(0).unwrap();
        assert_eq!(saved, [(600_000, "ore".to_string(), 9.5)]);
    }
}
