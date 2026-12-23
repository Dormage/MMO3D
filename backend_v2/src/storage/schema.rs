//! SQLite schema and one-time data migrations.
//!
//! The DDL and migration order follow the Java constructors in `PlayerStore`,
//! `ItemHistory`, `BlackMarket`, and `AuctionRepository`. A database created by
//! either server must stay readable by the other.

use std::path::Path;
use std::time::Duration;

use anyhow::Context;
use rusqlite::{Connection, OptionalExtension, params};

/// The Java sqlite-jdbc driver waits 3000 ms for a locked database by default.
const BUSY_TIMEOUT: Duration = Duration::from_millis(3000);

/// Open a connection configured the way `PlayerStore.open()` configures it.
pub fn open_connection(path: &Path) -> anyhow::Result<Connection> {
    let connection = Connection::open(path)
        .with_context(|| format!("opening SQLite database {}", path.display()))?;
    connection.busy_timeout(BUSY_TIMEOUT)?;
    // WAL keeps readers moving during the periodic position checkpoint.
    // NORMAL still fsyncs at checkpoints, but commit no longer waits for a
    // second sync on every 2 second save.
    connection.execute_batch("PRAGMA synchronous=NORMAL;")?;
    connection.execute_batch("PRAGMA foreign_keys=ON;")?;
    Ok(connection)
}

/// Create the database file, schema, and migrations. Matches the Java
/// `PlayerStore` constructor. Returns the initialized connection so the store
/// can keep it open.
pub fn initialize(path: &Path) -> anyhow::Result<Connection> {
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent)
            .with_context(|| format!("creating database directory {}", parent.display()))?;
    }
    let mut connection = open_connection(path)?;
    connection.execute_batch("PRAGMA journal_mode=WAL;")?;
    connection.execute_batch(INITIAL_SCHEMA)?;

    if !has_column(&connection, "characters", "look")? {
        connection
            .execute_batch("ALTER TABLE characters ADD COLUMN look INTEGER NOT NULL DEFAULT 0;")?;
    }

    connection.execute_batch(CHARACTER_SCHEMA)?;
    migrate_legacy_quests(&mut connection)?;
    initialize_auction(&mut connection)?;
    Ok(connection)
}

const INITIAL_SCHEMA: &str = "
CREATE TABLE IF NOT EXISTS raid_clock(
  skill TEXT PRIMARY KEY, ready_ms INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS arena_rank(
  character_id INTEGER PRIMARY KEY REFERENCES characters(id),
  rating INTEGER NOT NULL DEFAULT 1000,
  wins INTEGER NOT NULL DEFAULT 0,
  losses INTEGER NOT NULL DEFAULT 0,
  draws INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS chat_log(
  id INTEGER PRIMARY KEY, sent_ms INTEGER NOT NULL, account_id INTEGER NOT NULL,
  character_id INTEGER NOT NULL, sender TEXT NOT NULL, region TEXT NOT NULL,
  channel TEXT NOT NULL, recipient TEXT, message TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS chat_sender ON chat_log(account_id,channel,sent_ms);
CREATE TABLE IF NOT EXISTS accounts(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE, password TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS characters(
  id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id),
  name TEXT NOT NULL COLLATE NOCASE, region TEXT NOT NULL,
  x INTEGER, z INTEGER, height INTEGER, end_x INTEGER, end_z INTEGER, end_height INTEGER,
  progress INTEGER, look INTEGER NOT NULL DEFAULT 0, UNIQUE(account_id,name)
);
CREATE TABLE IF NOT EXISTS item_instances(
  id TEXT PRIMARY KEY, item_key TEXT NOT NULL, tier INTEGER NOT NULL,
  creator_character_id INTEGER NOT NULL REFERENCES characters(id),
  crafted_by TEXT NOT NULL, owner_id INTEGER REFERENCES characters(id),
  created_ms INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS item_ownership(
  sequence INTEGER PRIMARY KEY, instance_id TEXT NOT NULL REFERENCES item_instances(id),
  character_id INTEGER REFERENCES characters(id), username TEXT,
  reason TEXT NOT NULL, changed_ms INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ownership_chain ON item_ownership(instance_id,sequence);
CREATE TABLE IF NOT EXISTS market_pricing(
  category TEXT NOT NULL, tier INTEGER NOT NULL, base INTEGER NOT NULL,
  minimum INTEGER NOT NULL, maximum INTEGER NOT NULL, daily_target INTEGER NOT NULL,
  growth REAL NOT NULL, revision INTEGER NOT NULL, PRIMARY KEY(category,tier)
);
CREATE TABLE IF NOT EXISTS market_pool(
  instance_id TEXT PRIMARY KEY REFERENCES item_instances(id),
  item_key TEXT NOT NULL, tier INTEGER NOT NULL, paid INTEGER NOT NULL, sold_ms INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS market_type ON market_pool(item_key,tier);
CREATE TABLE IF NOT EXISTS market_demand(
  item_key TEXT NOT NULL, tier INTEGER NOT NULL, unmet REAL NOT NULL,
  multiplier REAL NOT NULL, velocity REAL NOT NULL, updated_ms INTEGER NOT NULL,
  PRIMARY KEY(item_key,tier)
);
CREATE TABLE IF NOT EXISTS market_series(
  id INTEGER PRIMARY KEY, item_key TEXT NOT NULL, tier INTEGER NOT NULL, category TEXT NOT NULL,
  at_ms INTEGER NOT NULL, stock INTEGER NOT NULL, unmet REAL NOT NULL, multiplier REAL NOT NULL,
  updated_ms INTEGER, policy TEXT NOT NULL, paid INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS market_series_type ON market_series(item_key,tier,at_ms);
CREATE INDEX IF NOT EXISTS market_payments ON market_series(at_ms) WHERE paid>0;
";

const CHARACTER_SCHEMA: &str = "
CREATE TABLE IF NOT EXISTS character_combat(
  character_id INTEGER PRIMARY KEY REFERENCES characters(id), state TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS character_inventory(
  character_id INTEGER PRIMARY KEY REFERENCES characters(id),
  revision INTEGER NOT NULL, snapshot TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS character_quests(
  character_id INTEGER NOT NULL REFERENCES characters(id),
  quest_id TEXT NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('active','completed')),
  progress_json TEXT NOT NULL,
  definition_version INTEGER NOT NULL,
  started_at INTEGER NOT NULL,
  completed_at INTEGER,
  updated_at INTEGER NOT NULL,
  PRIMARY KEY(character_id, quest_id)
);
CREATE INDEX IF NOT EXISTS quest_state ON character_quests(quest_id,state);
CREATE TABLE IF NOT EXISTS schema_migration(name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS character_action_log(
  id INTEGER PRIMARY KEY, character_id INTEGER NOT NULL, action TEXT NOT NULL,
  details TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS gold_ledger(
  id INTEGER PRIMARY KEY, character_id INTEGER NOT NULL, currency TEXT NOT NULL,
  delta INTEGER NOT NULL, balance_after INTEGER NOT NULL, reason TEXT NOT NULL,
  created_at INTEGER NOT NULL
);
";

const AUCTION_SCHEMA: &str = "
CREATE TABLE IF NOT EXISTS auction_orders(
  id INTEGER PRIMARY KEY AUTOINCREMENT, owner INTEGER NOT NULL REFERENCES characters(id),
  item_key TEXT NOT NULL, tier INTEGER NOT NULL, sell INTEGER NOT NULL,
  remaining INTEGER NOT NULL CHECK(remaining >= 0), price INTEGER NOT NULL CHECK(price>0),
  uid INTEGER NOT NULL, definition INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'OPEN', created_at INTEGER DEFAULT(unixepoch())
);
CREATE INDEX IF NOT EXISTS auction_matching
ON auction_orders(status,item_key,tier,sell,price,id);
CREATE INDEX IF NOT EXISTS auction_owner ON auction_orders(owner,status);
CREATE TABLE IF NOT EXISTS auction_fills(
  id INTEGER PRIMARY KEY, maker_order INTEGER NOT NULL REFERENCES auction_orders(id),
  taker_order INTEGER REFERENCES auction_orders(id), buyer INTEGER NOT NULL REFERENCES characters(id),
  seller INTEGER NOT NULL REFERENCES characters(id), quantity INTEGER NOT NULL,
  price INTEGER NOT NULL, filled_at INTEGER DEFAULT(unixepoch())
);
CREATE INDEX IF NOT EXISTS auction_product ON auction_orders(item_key,tier);
CREATE INDEX IF NOT EXISTS auction_execution ON auction_fills(maker_order,filled_at);
";

/// Previous 3D snapshots held both synthetic listings and real escrow. Only
/// `mine` rows were backed by the character's own items or funds.
const LEGACY_AUCTION_IMPORT: &str = "
INSERT INTO auction_orders(owner,item_key,tier,sell,remaining,price,uid,definition)
SELECT character_id, o.value->>'key', o.value->>'tier', o.value->>'sell',
       o.value->>'count', o.value->>'price', coalesce(o.value->>'uid',0),
       coalesce(o.value->>'definition',0)
FROM character_inventory, json_each(snapshot,'$.auction.orders') o
WHERE o.value->>'mine'=1 ORDER BY character_id, CAST(o.key AS INTEGER);
UPDATE character_inventory SET snapshot=json_remove(snapshot,'$.auction')
WHERE json_type(snapshot,'$.auction') IS NOT NULL;
";

fn has_column(connection: &Connection, table: &str, column: &str) -> anyhow::Result<bool> {
    let mut statement = connection.prepare(&format!("PRAGMA table_info({table})"))?;
    let mut rows = statement.query([])?;
    while let Some(row) = rows.next()? {
        let name: String = row.get(1)?;
        if name == column {
            return Ok(true);
        }
    }
    Ok(false)
}

/// Convert the old `snapshot.quests` map into `character_quests` once, then
/// record the `legacy_quests` marker. Unreadable snapshots stay untouched.
fn migrate_legacy_quests(connection: &mut Connection) -> anyhow::Result<()> {
    let migrated = connection
        .query_row(
            "SELECT 1 FROM schema_migration WHERE name='legacy_quests'",
            [],
            |_| Ok(true),
        )
        .optional()?
        .is_some();
    if migrated {
        return Ok(());
    }

    let now = crate::clock::now_ms();
    let transaction = connection.transaction()?;
    let snapshots: Vec<(i64, String)> = {
        let mut statement =
            transaction.prepare("SELECT character_id,snapshot FROM character_inventory")?;
        let rows = statement.query_map([], |row| {
            Ok((row.get::<_, i64>(0)?, row.get::<_, String>(1)?))
        })?;
        rows.collect::<Result<Vec<_>, _>>()?
    };

    {
        let mut insert = transaction.prepare(
            "INSERT OR IGNORE INTO character_quests
             (character_id,quest_id,state,progress_json,definition_version,started_at,completed_at,updated_at)
             VALUES(?1,?2,?3,'{}',0,?4,?5,?6)",
        )?;
        for (character_id, snapshot) in snapshots {
            let Ok(root) = serde_json::from_str::<serde_json::Value>(&snapshot) else {
                continue;
            };
            let Some(quests) = root.get("quests").and_then(|value| value.as_object()) else {
                continue;
            };
            for (quest_id, state) in quests {
                let Some(old) = number_as_int(state) else {
                    continue;
                };
                if old != 1 && old != 2 {
                    continue;
                }
                insert.execute(params![
                    character_id,
                    quest_id,
                    if old == 2 { "completed" } else { "active" },
                    now,
                    if old == 2 { Some(now) } else { None },
                    now,
                ])?;
            }
        }
    }
    transaction.execute(
        "INSERT INTO schema_migration(name) VALUES('legacy_quests')",
        [],
    )?;
    transaction.commit()?;
    Ok(())
}

/// Gson's `getAsInt` truncates floating-point values. Only the values 1 and 2
/// matter for the legacy quest conversion.
fn number_as_int(value: &serde_json::Value) -> Option<i32> {
    let number = value.as_number()?;
    if let Some(integer) = number.as_i64() {
        return Some(integer as i32);
    }
    if let Some(integer) = number.as_u64() {
        return Some(integer as i32);
    }
    number.as_f64().map(|float| float as i32)
}

fn initialize_auction(connection: &mut Connection) -> anyhow::Result<()> {
    let transaction = connection.transaction()?;
    transaction.execute_batch(AUCTION_SCHEMA)?;
    if !has_column(&transaction, "auction_orders", "instance_id")? {
        transaction.execute_batch(
            "ALTER TABLE auction_orders ADD COLUMN instance_id TEXT REFERENCES item_instances(id);",
        )?;
    }
    transaction.execute_batch(LEGACY_AUCTION_IMPORT)?;
    transaction.commit()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    type LegacyQuestRows = Vec<(String, String, String, i64, i64, Option<i64>, i64)>;

    fn names(connection: &Connection, kind: &str) -> Vec<String> {
        let sql = if kind == "table" {
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        } else {
            "SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        };
        let mut statement = connection.prepare(sql).unwrap();
        statement
            .query_map([], |row| row.get::<_, String>(0))
            .unwrap()
            .map(|row| row.unwrap())
            .collect()
    }

    #[test]
    fn creates_the_java_tables_and_indexes() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("mmo.sqlite");
        initialize(&path).unwrap();

        let connection = open_connection(&path).unwrap();
        let mut expected_tables = vec![
            "accounts",
            "arena_rank",
            "auction_fills",
            "auction_orders",
            "character_action_log",
            "character_combat",
            "character_inventory",
            "character_quests",
            "characters",
            "chat_log",
            "gold_ledger",
            "item_instances",
            "item_ownership",
            "market_demand",
            "market_pool",
            "market_pricing",
            "market_series",
            "raid_clock",
            "schema_migration",
        ];
        expected_tables.sort_unstable();
        assert_eq!(names(&connection, "table"), expected_tables);
        assert_eq!(
            names(&connection, "index"),
            [
                "auction_execution",
                "auction_matching",
                "auction_owner",
                "auction_product",
                "chat_sender",
                "market_payments",
                "market_series_type",
                "market_type",
                "ownership_chain",
                "quest_state",
            ]
        );

        assert!(!has_column(&connection, "characters", "missing").unwrap());
        assert!(has_column(&connection, "characters", "look").unwrap());
        assert!(has_column(&connection, "auction_orders", "instance_id").unwrap());
    }

    #[test]
    fn runs_schema_initialization_twice() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("mmo.sqlite");
        initialize(&path).unwrap();
        initialize(&path).unwrap();

        let connection = open_connection(&path).unwrap();
        let markers: i64 = connection
            .query_row(
                "SELECT count(*) FROM schema_migration WHERE name='legacy_quests'",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(markers, 1);
    }

    fn seed_character(connection: &Connection, snapshot: &str) {
        connection
            .execute(
                "INSERT INTO accounts(id,username,password) VALUES(1,'hero','x')",
                [],
            )
            .unwrap();
        connection
            .execute(
                "INSERT INTO characters(id,account_id,name,region) VALUES(1,1,'hero','town')",
                [],
            )
            .unwrap();
        connection
            .execute(
                "INSERT INTO character_inventory(character_id,revision,snapshot) VALUES(1,0,?1)",
                [snapshot],
            )
            .unwrap();
    }

    #[test]
    fn migrates_legacy_quests_once() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("mmo.sqlite");
        initialize(&path).unwrap();
        let connection = open_connection(&path).unwrap();
        connection
            .execute(
                "DELETE FROM schema_migration WHERE name='legacy_quests'",
                [],
            )
            .unwrap();
        seed_character(
            &connection,
            r#"{"quests":{"intro":1,"cave":2,"other":3,"text":"1"}}"#,
        );
        drop(connection);

        initialize(&path).unwrap();
        let connection = open_connection(&path).unwrap();
        let mut statement = connection
            .prepare("SELECT quest_id,state,progress_json,definition_version,started_at,completed_at,updated_at FROM character_quests ORDER BY quest_id")
            .unwrap();
        let rows: LegacyQuestRows = statement
            .query_map([], |row| {
                Ok((
                    row.get(0)?,
                    row.get(1)?,
                    row.get(2)?,
                    row.get(3)?,
                    row.get(4)?,
                    row.get(5)?,
                    row.get(6)?,
                ))
            })
            .unwrap()
            .map(|row| row.unwrap())
            .collect();
        assert_eq!(rows.len(), 2);
        assert_eq!(rows[0].0, "cave");
        assert_eq!(rows[0].1, "completed");
        assert_eq!(rows[0].2, "{}");
        assert_eq!(rows[0].3, 0);
        assert_eq!(rows[0].4, rows[0].6);
        assert_eq!(rows[0].5, Some(rows[0].4));
        assert_eq!(rows[1].0, "intro");
        assert_eq!(rows[1].1, "active");
        assert_eq!(rows[1].5, None);
        assert!(rows[1].4 > 0);

        let marker: i64 = connection
            .query_row(
                "SELECT count(*) FROM schema_migration WHERE name='legacy_quests'",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(marker, 1);
    }

    #[test]
    fn ignores_legacy_snapshots_without_a_quest_map() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("mmo.sqlite");
        initialize(&path).unwrap();
        let connection = open_connection(&path).unwrap();
        connection
            .execute(
                "DELETE FROM schema_migration WHERE name='legacy_quests'",
                [],
            )
            .unwrap();
        seed_character(&connection, r#"{"quests":[],"gold":3}"#);
        drop(connection);

        initialize(&path).unwrap();
        let connection = open_connection(&path).unwrap();
        let count: i64 = connection
            .query_row("SELECT count(*) FROM character_quests", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(count, 0);
        let snapshot: String = connection
            .query_row(
                "SELECT snapshot FROM character_inventory WHERE character_id=1",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(snapshot, r#"{"quests":[],"gold":3}"#);
    }

    #[test]
    fn imports_legacy_auction_orders_and_strips_the_snapshot_section() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("mmo.sqlite");
        initialize(&path).unwrap();
        let connection = open_connection(&path).unwrap();
        seed_character(
            &connection,
            r#"{"gold":5,"auction":{"orders":[{"key":"sword","tier":2,"sell":1,"count":1,"price":50,"mine":1,"uid":7,"definition":3}]}}"#,
        );
        drop(connection);

        initialize(&path).unwrap();
        let connection = open_connection(&path).unwrap();
        let order: (i64, String, i64, i64, i64, i64, i64, i64) = connection
            .query_row(
                "SELECT owner,item_key,tier,sell,remaining,price,uid,definition FROM auction_orders",
                [],
                |row| {
                    Ok((
                        row.get(0)?,
                        row.get(1)?,
                        row.get(2)?,
                        row.get(3)?,
                        row.get(4)?,
                        row.get(5)?,
                        row.get(6)?,
                        row.get(7)?,
                    ))
                },
            )
            .unwrap();
        assert_eq!(order, (1, "sword".to_string(), 2, 1, 1, 50, 7, 3));

        let snapshot: String = connection
            .query_row(
                "SELECT snapshot FROM character_inventory WHERE character_id=1",
                [],
                |row| row.get(0),
            )
            .unwrap();
        let value: serde_json::Value = serde_json::from_str(&snapshot).unwrap();
        assert_eq!(value["gold"], 5);
        assert!(value.get("auction").is_none());

        initialize(&path).unwrap();
        let count: i64 = connection
            .query_row("SELECT count(*) FROM auction_orders", [], |row| row.get(0))
            .unwrap();
        assert_eq!(count, 1);
    }
}
