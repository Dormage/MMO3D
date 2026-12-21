//! Auction storage. The command logic lives in the application layer; this
//! module owns the orders, fills, escrow checks, and history query.

use std::sync::Arc;

use anyhow::bail;
use rusqlite::{OptionalExtension, ToSql};

use crate::clock;
use crate::storage::item_history;
use crate::storage::store::{Store, save_inventory_tx};
use serde::Serialize;

#[derive(Debug, Clone, PartialEq)]
pub struct Order {
    pub id: i64,
    pub owner: i64,
    pub key: String,
    pub tier: i64,
    pub sell: bool,
    pub count: i64,
    pub price: i64,
    pub uid: i64,
    pub definition: i64,
    pub instance_id: Option<String>,
    pub crafted_by: Option<String>,
}

impl Order {
    pub fn remaining(&self, count: i64) -> Self {
        Self {
            count,
            ..self.clone()
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Bucket {
    pub index: i64,
    pub units: i64,
    pub gold: i64,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct History {
    pub key: String,
    pub tier: i64,
    pub days: i64,
    pub start: i64,
    pub step: i64,
    pub points: Vec<Bucket>,
}

pub struct AuctionRepository {
    store: Arc<Store>,
}

impl AuctionRepository {
    pub fn new(store: Arc<Store>) -> Self {
        Self { store }
    }

    pub fn transaction<T>(
        &self,
        work: impl FnOnce(&Tx<'_>) -> anyhow::Result<T>,
    ) -> anyhow::Result<T> {
        let mut connection = self.store.connect()?;
        let transaction = connection.transaction()?;
        let result = work(&Tx {
            connection: &transaction,
        })?;
        transaction.commit()?;
        Ok(result)
    }

    pub fn open_orders(&self) -> anyhow::Result<Vec<Order>> {
        self.transaction(|tx| tx.query("ORDER BY id", &[]))
    }

    pub fn history(&self, key: &str, tier: i64, days: i64) -> anyhow::Result<History> {
        if !(1..=6).contains(&tier) || !matches!(days, 1 | 7 | 28) {
            bail!("Invalid history window");
        }
        let step = if days == 1 { 3_600 } else { 86_400 };
        let end = clock::now_ms() / 1000 + 1;
        let start = end - days * 86_400;
        let points = self.transaction(|tx| {
            let mut statement = tx.connection.prepare(
                "SELECT (f.filled_at-?1)/?2,sum(f.quantity),sum(f.quantity*f.price)
                 FROM auction_orders o JOIN auction_fills f ON f.maker_order=o.id
                 WHERE o.item_key=?3 AND o.tier=?4 AND f.filled_at>=?5 AND f.filled_at<?6
                 GROUP BY 1 ORDER BY 1",
            )?;
            let rows = statement.query_map(
                rusqlite::params![start, step, key, tier, start, end],
                |row| {
                    Ok(Bucket {
                        index: row.get(0)?,
                        units: row.get(1)?,
                        gold: row.get(2)?,
                    })
                },
            )?;
            Ok(rows.collect::<Result<Vec<_>, _>>()?)
        })?;
        Ok(History {
            key: key.to_string(),
            tier,
            days,
            start,
            step,
            points,
        })
    }
}

pub struct Tx<'a> {
    connection: &'a rusqlite::Connection,
}

impl Tx<'_> {
    pub fn query(&self, clause: &str, args: &[&dyn ToSql]) -> anyhow::Result<Vec<Order>> {
        let sql = format!(
            "SELECT *, (SELECT crafted_by FROM item_instances WHERE id=auction_orders.instance_id) AS crafted_by
             FROM auction_orders WHERE status='OPEN' {clause}"
        );
        let mut statement = self.connection.prepare(&sql)?;
        let mut rows = statement.query(args)?;
        let mut result = Vec::new();
        while let Some(row) = rows.next()? {
            result.push(Order {
                id: row.get("id")?,
                owner: row.get("owner")?,
                key: row.get("item_key")?,
                tier: row.get("tier")?,
                sell: row.get("sell")?,
                count: row.get("remaining")?,
                price: row.get("price")?,
                uid: row.get("uid")?,
                definition: row.get("definition")?,
                instance_id: row.get("instance_id")?,
                crafted_by: row.get("crafted_by")?,
            });
        }
        Ok(result)
    }

    pub fn check_limit(&self, owner: i64) -> anyhow::Result<()> {
        if self.query("AND owner=? LIMIT 97", &[&owner])?.len() > 96 {
            bail!("Cancel an existing order first.");
        }
        Ok(())
    }

    pub fn find(&self, id: i64) -> anyhow::Result<Order> {
        let rows = self.query("AND id=?", &[&id])?;
        rows.into_iter()
            .next()
            .ok_or_else(|| anyhow::anyhow!("That listing is no longer available."))
    }

    pub fn matches(&self, order: &Order) -> anyhow::Result<Vec<Order>> {
        let (clause, price) = if order.sell {
            (
                "AND owner<>? AND item_key=? AND tier=? AND sell=? AND price>=? ORDER BY price DESC,id",
                order.price,
            )
        } else {
            (
                "AND owner<>? AND item_key=? AND tier=? AND sell=? AND price<=? ORDER BY price,id",
                order.price,
            )
        };
        let sell = if order.sell { 0i64 } else { 1i64 };
        self.query(
            clause,
            &[&order.owner, &order.key, &order.tier, &sell, &price],
        )
    }

    pub fn transfer(&self, uuid: &str, seller: i64, buyer: i64) -> anyhow::Result<()> {
        item_history::transfer(
            self.connection,
            uuid,
            Some(seller),
            Some(buyer),
            "auction",
            clock::now_ms(),
        )
    }

    pub fn create(&self, order: &Order) -> anyhow::Result<Order> {
        let id: i64 = self.connection.query_row(
            "INSERT INTO auction_orders(owner,item_key,tier,sell,remaining,price,uid,definition,instance_id)
             VALUES(?1,?2,?3,?4,?5,?6,?7,?8,?9) RETURNING id",
            rusqlite::params![
                order.owner,
                order.key,
                order.tier,
                order.sell,
                order.count,
                order.price,
                order.uid,
                order.definition,
                order.instance_id
            ],
            |row| row.get(0),
        )?;
        Ok(Order {
            id,
            ..order.clone()
        })
    }

    pub fn update(&self, order: &Order, cancel: bool) -> anyhow::Result<()> {
        let status = if cancel {
            "CANCELLED"
        } else if order.count == 0 {
            "FILLED"
        } else {
            "OPEN"
        };
        let changed = self.connection.execute(
            "UPDATE auction_orders SET remaining=?1,status=?2 WHERE id=?3 AND status='OPEN'",
            rusqlite::params![order.count, status, order.id],
        )?;
        if changed != 1 {
            bail!("Order changed during settlement");
        }
        Ok(())
    }

    pub fn fill(
        &self,
        maker: &Order,
        incoming: Option<i64>,
        actor: i64,
        n: i64,
    ) -> anyhow::Result<()> {
        self.connection.execute(
            "INSERT INTO auction_fills(maker_order,taker_order,buyer,seller,quantity,price)
             VALUES(?1,?2,?3,?4,?5,?6)",
            rusqlite::params![
                maker.id,
                incoming,
                if maker.sell { actor } else { maker.owner },
                if maker.sell { maker.owner } else { actor },
                n,
                maker.price
            ],
        )?;
        Ok(())
    }

    pub fn inventory(&self, owner: i64) -> anyhow::Result<String> {
        self.connection
            .query_row(
                "SELECT snapshot FROM character_inventory WHERE character_id=?1",
                [owner],
                |row| row.get(0),
            )
            .optional()?
            .ok_or_else(|| anyhow::anyhow!("Missing auction owner"))
    }

    pub fn save(&self, owner: i64, revision: i64, data: &str) -> anyhow::Result<()> {
        if !save_inventory_tx(self.connection, owner, revision, data, "auction_settlement")? {
            bail!("Inventory changed. Try again.");
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::storage::store::Store;
    use rusqlite::params;

    fn fixture() -> (tempfile::TempDir, Arc<Store>, AuctionRepository) {
        let directory = tempfile::tempdir().unwrap();
        let store = Arc::new(Store::open(directory.path().join("mmo.sqlite")).unwrap());
        let repository = AuctionRepository::new(store.clone());
        (directory, store, repository)
    }

    fn account(store: &Store, name: &str) -> i64 {
        let account = store.authenticate(name, "secret", true, false).unwrap();
        store.list(account).unwrap()[0].id
    }

    fn order(owner: i64, sell: bool, price: i64, count: i64) -> Order {
        Order {
            id: 0,
            owner,
            key: "weapon1".to_string(),
            tier: 1,
            sell,
            count,
            price,
            uid: 0,
            definition: 1,
            instance_id: None,
            crafted_by: None,
        }
    }

    #[test]
    fn orders_match_in_price_time_order_and_update() {
        let (_directory, store, repository) = fixture();
        let maker = account(&store, "Maker");
        let taker = account(&store, "Taker");
        let other = account(&store, "Other");
        let resting_buy = repository
            .transaction(|tx| tx.create(&order(maker, false, 120, 2)))
            .unwrap();
        let resting_sell = repository
            .transaction(|tx| tx.create(&order(other, true, 90, 2)))
            .unwrap();
        let incoming_sell = repository
            .transaction(|tx| tx.create(&order(taker, true, 100, 1)))
            .unwrap();
        assert_eq!(resting_buy.id, 1);
        assert_eq!(resting_sell.id, 2);
        assert_eq!(incoming_sell.id, 3);

        let open = repository.open_orders().unwrap();
        assert_eq!(
            open.iter().map(|order| order.id).collect::<Vec<_>>(),
            vec![1, 2, 3]
        );
        let matches = repository
            .transaction(|tx| tx.matches(&incoming_sell))
            .unwrap();
        assert_eq!(matches.len(), 1);
        assert_eq!(matches[0].id, 1);
        let incoming_buy = order(taker, false, 100, 1);
        let matches = repository
            .transaction(|tx| tx.matches(&incoming_buy))
            .unwrap();
        assert_eq!(matches.len(), 1);
        assert_eq!(matches[0].id, 2);

        repository
            .transaction(|tx| {
                tx.update(&resting_buy.remaining(1), false)?;
                tx.fill(&resting_buy, Some(incoming_sell.id), taker, 1)?;
                tx.update(&incoming_sell.remaining(0), false)?;
                Ok(())
            })
            .unwrap();
        let open = repository.open_orders().unwrap();
        assert_eq!(
            open.iter()
                .map(|order| (order.id, order.count))
                .collect::<Vec<_>>(),
            vec![(1, 1), (2, 2)]
        );
        let fill: (i64, i64, i64, i64, i64) = store
            .connect()
            .unwrap()
            .query_row(
                "SELECT maker_order,taker_order,buyer,seller,quantity FROM auction_fills",
                [],
                |row| {
                    Ok((
                        row.get(0)?,
                        row.get(1)?,
                        row.get(2)?,
                        row.get(3)?,
                        row.get(4)?,
                    ))
                },
            )
            .unwrap();
        assert_eq!(fill, (1, 3, maker, taker, 1));
        let error = repository
            .transaction(|tx| tx.find(999))
            .unwrap_err()
            .to_string();
        assert_eq!(error, "That listing is no longer available.");
    }

    #[test]
    fn check_limit_rejects_the_97th_open_order() {
        let (_directory, store, repository) = fixture();
        let owner = account(&store, "Lister");
        repository
            .transaction(|tx| {
                for _ in 0..96 {
                    tx.create(&order(owner, false, 10, 1))?;
                }
                tx.check_limit(owner)?;
                tx.create(&order(owner, false, 10, 1))?;
                assert_eq!(
                    tx.check_limit(owner).unwrap_err().to_string(),
                    "Cancel an existing order first."
                );
                Ok(())
            })
            .unwrap();
    }

    #[test]
    fn history_buckets_fills_and_validates_the_window() {
        let (_directory, store, repository) = fixture();
        let owner = account(&store, "Maker");
        let maker = repository
            .transaction(|tx| tx.create(&order(owner, true, 50, 2)))
            .unwrap();
        let end = clock::now_ms() / 1000 + 1;
        let filled_at = end - 10;
        store
            .connect()
            .unwrap()
            .execute(
                "INSERT INTO auction_fills(maker_order,taker_order,buyer,seller,quantity,price,filled_at)
                 VALUES(?1,NULL,?2,?3,2,50,?4)",
                params![maker.id, owner, owner, filled_at],
            )
            .unwrap();
        let history = repository.history("weapon1", 1, 1).unwrap();
        assert_eq!(history.start, end - 86_400);
        assert_eq!(history.step, 3_600);
        assert_eq!(history.points.len(), 1);
        assert_eq!(history.points[0].index, 23);
        assert_eq!(history.points[0].units, 2);
        assert_eq!(history.points[0].gold, 100);
        assert_eq!(
            repository.history("weapon1", 1, 2).unwrap_err().to_string(),
            "Invalid history window"
        );
        assert_eq!(
            repository.history("weapon1", 7, 1).unwrap_err().to_string(),
            "Invalid history window"
        );
    }

    #[test]
    fn save_checks_the_bag_revision_and_transfer_moves_the_instance() {
        let (_directory, store, repository) = fixture();
        let seller = account(&store, "Seller");
        let buyer = account(&store, "Buyer");
        store.inventory(seller, r#"{"gold":0,"slots":{}}"#).unwrap();
        let connection = store.connect().unwrap();
        connection
            .execute(
                "INSERT INTO item_instances(id,item_key,tier,creator_character_id,crafted_by,owner_id,created_ms)
                 VALUES('auction-1','weapon1',1,?1,'Seller',?1,1)",
                [seller],
            )
            .unwrap();
        let moved = repository
            .transaction(|tx| {
                tx.transfer("auction-1", seller, buyer)?;
                let owner: Option<i64> = tx.connection.query_row(
                    "SELECT owner_id FROM item_instances WHERE id='auction-1'",
                    [],
                    |row| row.get(0),
                )?;
                Ok(owner)
            })
            .unwrap();
        assert_eq!(moved, Some(buyer));
        let revision: i64 = connection
            .query_row(
                "SELECT revision FROM character_inventory WHERE character_id=?1",
                [seller],
                |row| row.get(0),
            )
            .unwrap();
        repository
            .transaction(|tx| {
                tx.save(seller, revision, r#"{"gold":1,"slots":{}}"#)?;
                assert_eq!(
                    tx.save(seller, revision, r#"{"gold":2,"slots":{}}"#)
                        .unwrap_err()
                        .to_string(),
                    "Inventory changed. Try again."
                );
                Ok(())
            })
            .unwrap();
    }
}
