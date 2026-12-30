//! Port of `PlayerStore`. Inventory writes that touch crafted item history and
//! the market are added with those modules; the reads and account operations
//! here match the Java behavior and SQL.

use std::collections::BTreeMap;
use std::ops::{Deref, DerefMut};
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use anyhow::{Context, bail};
use rusqlite::{Connection, OptionalExtension, params};
use serde::Serialize;
use serde_json::{Map, Value, json};

use crate::security;
use crate::storage::item_history;
use crate::storage::market::{BlackMarket, Sale};
use crate::storage::schema;

const LOOK_COUNTS: [u32; 8] = [3, 4, 5, 6, 5, 8, 5, 5];

/// Database path and one cached connection. Callers that run at the same time
/// get a temporary extra connection; sequential operations reuse the cache.
pub struct Store {
    path: PathBuf,
    connection: Mutex<Option<Connection>>,
}

/// A connection borrowed from the cache. Dropping the guard returns the
/// connection to the cache when the slot is empty; otherwise it closes.
pub struct ConnectionGuard<'a> {
    store: &'a Store,
    connection: Option<Connection>,
}

impl Deref for ConnectionGuard<'_> {
    type Target = Connection;

    fn deref(&self) -> &Connection {
        self.connection
            .as_ref()
            .expect("connection guard is populated")
    }
}

impl DerefMut for ConnectionGuard<'_> {
    fn deref_mut(&mut self) -> &mut Connection {
        self.connection
            .as_mut()
            .expect("connection guard is populated")
    }
}

impl Drop for ConnectionGuard<'_> {
    fn drop(&mut self) {
        let Some(connection) = self.connection.take() else {
            return;
        };
        let mut cached = self
            .store
            .connection
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        if cached.is_none() {
            *cached = Some(connection);
        }
    }
}

/// A navigation point. `y` is stored in the `z` column, matching Java
/// `NavigationMap.Point(x, y, height)`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Point {
    pub x: i32,
    pub y: i32,
    pub height: i32,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Location {
    pub start: Point,
    pub end: Point,
    pub progress: i32,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Hero {
    pub id: i64,
    pub name: String,
    pub region: String,
    pub home_city: String,
    pub location: Option<Location>,
    pub look: i32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct RosterEntry {
    pub id: i64,
    pub name: String,
    pub region: String,
    pub inventory: Option<String>,
    pub look: i32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct QuestRow {
    pub quest_id: String,
    pub state: String,
    pub progress: String,
    pub definition_version: i64,
    pub started_at: i64,
    pub completed_at: Option<i64>,
    pub updated_at: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Wealth {
    pub name: String,
    pub gold: i64,
}

/// One worn piece remembered with a survival run.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, serde::Deserialize)]
pub struct WornItem {
    pub slot: String,
    pub key: String,
    pub tier: i32,
}

/// One entry of the survival arena leaderboard.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SurvivalScore {
    pub name: String,
    pub damage: i64,
    pub survival_ms: i64,
    pub kills: i64,
    pub gear: Vec<WornItem>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Ranking {
    pub name: String,
    pub rating: i64,
    pub wins: i64,
    pub losses: i64,
    pub draws: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ChatRow {
    pub id: i64,
    pub sent_ms: i64,
    pub character: i64,
    pub sender: String,
    pub region: String,
    pub channel: String,
    pub recipient: Option<String>,
    pub message: String,
}

/// Game masters keep their gear when they die.
pub const GM: &str = "gm";
/// Accounts of admin-run bots. They sign in with the bot key, never with a
/// password, and stay off the leaderboards.
pub const BOT: &str = "bot";
/// Every role the dashboard can assign. New accounts are players.
pub const ROLES: [&str; 2] = ["player", GM];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TradeSide {
    pub id: i64,
    pub revision: i64,
    pub snapshot: String,
    pub instances: Vec<String>,
}

/// One chat line to persist. The fields match the Java `recordChat` arguments.
pub struct ChatEntry<'a> {
    pub account: i64,
    pub character: i64,
    pub sender: &'a str,
    pub region: &'a str,
    pub channel: &'a str,
    pub recipient: Option<&'a str>,
    pub message: &'a str,
    pub now: i64,
}

impl Store {
    /// Open an existing database or create it with the full Java schema.
    pub fn open(path: PathBuf) -> anyhow::Result<Self> {
        let connection = schema::initialize(&path)?;
        Ok(Self {
            path,
            connection: Mutex::new(Some(connection)),
        })
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    /// Reuse the cached connection with foreign keys enabled. If another
    /// caller holds it, open a temporary connection for this operation.
    pub fn connect(&self) -> anyhow::Result<ConnectionGuard<'_>> {
        let cached = self
            .connection
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
            .take();
        let connection = match cached {
            Some(connection) => connection,
            None => schema::open_connection(&self.path)?,
        };
        Ok(ConnectionGuard {
            store: self,
            connection: Some(connection),
        })
    }

    pub fn character_name(&self, id: i64) -> anyhow::Result<String> {
        let connection = self.connect()?;
        character_name(&connection, id)
    }

    pub fn brood_ready(&self) -> anyhow::Result<i64> {
        let connection = self.connect()?;
        Ok(connection
            .query_row(
                "SELECT ready_ms FROM raid_clock WHERE skill='brood'",
                [],
                |row| row.get(0),
            )
            .optional()?
            .unwrap_or(0))
    }

    pub fn claim_brood(&self, now: i64, ready: i64) -> anyhow::Result<bool> {
        let connection = self.connect()?;
        let changed = connection.execute(
            "INSERT INTO raid_clock VALUES('brood',?1)
             ON CONFLICT(skill) DO UPDATE SET ready_ms=excluded.ready_ms WHERE raid_clock.ready_ms<=?2",
            params![ready, now],
        )?;
        Ok(changed == 1)
    }

    pub fn inventory(&self, id: i64, initial: &str) -> anyhow::Result<String> {
        let connection = self.connect()?;
        connection.execute(
            "INSERT OR IGNORE INTO character_inventory VALUES(?1,0,?2)",
            params![id, initial],
        )?;
        connection
            .query_row(
                "SELECT snapshot FROM character_inventory WHERE character_id=?1",
                [id],
                |row| row.get(0),
            )
            .optional()?
            .ok_or_else(|| anyhow::anyhow!("Missing inventory"))
    }

    /// One conditional write covers the bag, worn gear, vault, escrow, and
    /// drops. A market sale is accepted in the same transaction after the
    /// revision check succeeds.
    pub fn save_inventory(
        &self,
        market: &BlackMarket,
        id: i64,
        revision: i64,
        snapshot: &str,
        reason: &str,
        sale: Option<&Sale>,
    ) -> anyhow::Result<bool> {
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        if !save_inventory_tx(&transaction, id, revision, snapshot, reason)? {
            transaction.rollback()?;
            return Ok(false);
        }
        if let Some(sale) = sale {
            market.accept(&transaction, sale, id)?;
        }
        transaction.commit()?;
        Ok(true)
    }

    /// Record that ownerless items left the game for good. Their history stays
    /// readable, but nothing can hand them out again.
    pub fn destroy_items(&self, instances: &[String], reason: &str) -> anyhow::Result<()> {
        if instances.is_empty() {
            return Ok(());
        }
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        let now = crate::clock::now_ms();
        for instance in instances {
            item_history::log(&transaction, instance, None, reason, now)?;
        }
        transaction.commit()?;
        Ok(())
    }

    /// Save a death. The victim's items are first recorded as lost, then the
    /// looted ones move on to the killer, all in one transaction.
    pub fn settle_death(
        &self,
        victim: &TradeSide,
        killer: Option<&TradeSide>,
    ) -> anyhow::Result<()> {
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        let save = |side: &TradeSide, reason: &str| -> anyhow::Result<()> {
            if !save_inventory_tx(&transaction, side.id, side.revision, &side.snapshot, reason)? {
                bail!("Inventory of character {} changed", side.id);
            }
            Ok(())
        };
        save(victim, "death")?;
        if let Some(killer) = killer {
            let now = crate::clock::now_ms();
            for instance in &killer.instances {
                item_history::transfer(
                    &transaction,
                    instance,
                    None,
                    Some(killer.id),
                    "player_kill",
                    now,
                )?;
            }
            save(killer, "player_kill")?;
        }
        transaction.commit()?;
        Ok(())
    }

    /// The role of the account that owns a character.
    pub fn role(&self, character: i64) -> anyhow::Result<String> {
        let role = self
            .connect()?
            .query_row(
                "SELECT a.role FROM accounts a JOIN characters c ON c.account_id=a.id WHERE c.id=?1",
                [character],
                |row| row.get(0),
            )
            .optional()?;
        Ok(role.unwrap_or_else(|| ROLES[0].to_string()))
    }

    /// Give an account a role. Returns its username, or `None` when the account
    /// or the role does not exist.
    pub fn set_role(&self, account: i64, role: &str) -> anyhow::Result<Option<String>> {
        if !ROLES.contains(&role) {
            return Ok(None);
        }
        Ok(self
            .connect()?
            .query_row(
                "UPDATE accounts SET role=?1 WHERE id=?2 AND role<>'bot' RETURNING username",
                params![role, account],
                |row| row.get(0),
            )
            .optional()?)
    }

    /// Direct trade. Both crafted instances move first, then both bag
    /// revisions are checked in one transaction.
    pub fn exchange(&self, a: &TradeSide, b: &TradeSide) -> anyhow::Result<()> {
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        let now = crate::clock::now_ms();
        for instance in &a.instances {
            item_history::transfer(
                &transaction,
                instance,
                Some(a.id),
                Some(b.id),
                "direct_trade",
                now,
            )?;
        }
        for instance in &b.instances {
            item_history::transfer(
                &transaction,
                instance,
                Some(b.id),
                Some(a.id),
                "direct_trade",
                now,
            )?;
        }
        for side in [a, b] {
            if !save_inventory_tx(
                &transaction,
                side.id,
                side.revision,
                &side.snapshot,
                "direct_trade",
            )? {
                transaction.rollback()?;
                bail!("Inventory changed. Trade cancelled.");
            }
        }
        transaction.commit()?;
        Ok(())
    }

    /// Complete inventory rewards and quest state in one transaction. `claim`
    /// hands over what the reward takes from elsewhere, before the bag is saved.
    #[allow(clippy::too_many_arguments)]
    pub fn complete_quest(
        &self,
        character_id: i64,
        bag_revision: i64,
        snapshot: &str,
        quest_id: &str,
        progress: &str,
        version: i64,
        now: i64,
        claim: impl FnOnce(&Connection) -> anyhow::Result<()>,
    ) -> anyhow::Result<bool> {
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        claim(&transaction)?;
        if !save_inventory_tx(
            &transaction,
            character_id,
            bag_revision,
            snapshot,
            "quest_complete",
        )? {
            transaction.rollback()?;
            return Ok(false);
        }
        let changed = transaction.execute(
            "UPDATE character_quests SET state='completed',progress_json=?1,definition_version=?2,
             completed_at=?3,updated_at=?4 WHERE character_id=?5 AND quest_id=?6 AND state='active'",
            params![progress, version, now, now, character_id, quest_id],
        )?;
        if changed != 1 {
            transaction.rollback()?;
            return Ok(false);
        }
        transaction.commit()?;
        Ok(true)
    }

    /// Quests that other characters of the same account have finished.
    pub fn quests_of_siblings(&self, character_id: i64) -> anyhow::Result<Vec<String>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT DISTINCT q.quest_id FROM characters own
             JOIN characters other ON other.account_id=own.account_id AND other.id<>own.id
             JOIN character_quests q ON q.character_id=other.id AND q.state='completed'
             WHERE own.id=?1 ORDER BY q.quest_id",
        )?;
        let rows = statement.query_map([character_id], |row| row.get(0))?;
        Ok(rows.collect::<Result<Vec<_>, _>>()?)
    }

    /// Mark a quest as done without a reward.
    pub fn skip_quest(
        &self,
        character_id: i64,
        quest_id: &str,
        version: i64,
        now: i64,
    ) -> anyhow::Result<()> {
        self.connect()?.execute(
            "INSERT INTO character_quests
             (character_id,quest_id,state,progress_json,definition_version,started_at,completed_at,updated_at)
             VALUES(?1,?2,'completed','{}',?3,?4,?4,?4)
             ON CONFLICT(character_id,quest_id) DO UPDATE
             SET state='completed',completed_at=?4,updated_at=?4 WHERE state='active'",
            params![character_id, quest_id, version, now],
        )?;
        Ok(())
    }

    /// The city where a character starts.
    pub fn home_city(&self, character_id: i64) -> anyhow::Result<String> {
        Ok(self.connect()?.query_row(
            "SELECT home_city FROM characters WHERE id=?1",
            [character_id],
            |row| row.get(0),
        )?)
    }

    pub fn quests(&self, character_id: i64) -> anyhow::Result<Vec<QuestRow>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT quest_id,state,progress_json,definition_version,started_at,completed_at,updated_at
             FROM character_quests WHERE character_id=?1 ORDER BY started_at,quest_id",
        )?;
        let rows = statement.query_map([character_id], |row| {
            Ok(QuestRow {
                quest_id: row.get(0)?,
                state: row.get(1)?,
                progress: row.get(2)?,
                definition_version: row.get(3)?,
                started_at: row.get(4)?,
                completed_at: row.get(5)?,
                updated_at: row.get(6)?,
            })
        })?;
        Ok(rows.collect::<Result<Vec<_>, _>>()?)
    }

    pub fn accept_quest(
        &self,
        character_id: i64,
        quest_id: &str,
        progress: &str,
        version: i64,
        now: i64,
    ) -> anyhow::Result<bool> {
        let connection = self.connect()?;
        let changed = connection.execute(
            "INSERT OR IGNORE INTO character_quests
             (character_id,quest_id,state,progress_json,definition_version,started_at,updated_at)
             VALUES(?1,?2,'active',?3,?4,?5,?6)",
            params![character_id, quest_id, progress, version, now, now],
        )?;
        Ok(changed == 1)
    }

    pub fn save_quest_progress(
        &self,
        character_id: i64,
        quest_id: &str,
        progress: &str,
        version: i64,
        now: i64,
    ) -> anyhow::Result<bool> {
        let connection = self.connect()?;
        let changed = connection.execute(
            "UPDATE character_quests SET progress_json=?1,definition_version=?2,updated_at=?3
             WHERE character_id=?4 AND quest_id=?5 AND state='active'",
            params![progress, version, now, character_id, quest_id],
        )?;
        Ok(changed == 1)
    }

    pub fn active_quest_counts(&self) -> anyhow::Result<BTreeMap<String, i64>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT quest_id,COUNT(*) FROM character_quests WHERE state='active' GROUP BY quest_id",
        )?;
        let rows = statement
            .query_map([], |row| {
                Ok((row.get::<_, String>(0)?, row.get::<_, i64>(1)?))
            })?
            .collect::<Result<BTreeMap<_, _>, _>>()?;
        Ok(rows)
    }

    pub fn active_quest_players(&self, quest_id: &str) -> anyhow::Result<i64> {
        let connection = self.connect()?;
        Ok(connection.query_row(
            "SELECT COUNT(*) FROM character_quests WHERE quest_id=?1 AND state='active'",
            [quest_id],
            |row| row.get(0),
        )?)
    }

    /// Rows for `/api/players`. The map fields and value shapes match Java
    /// `dashboardCharacters()`.
    pub fn dashboard_characters(&self) -> anyhow::Result<Vec<Value>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT c.id,c.account_id,a.username,c.name,c.region,c.x,c.z,c.height,c.end_x,c.end_z,c.end_height,c.progress,
                    i.snapshot inventory,a.role,c.suspended,a.suspended
             FROM characters c JOIN accounts a ON a.id=c.account_id
             LEFT JOIN character_inventory i ON i.character_id=c.id ORDER BY c.id",
        )?;
        let mut rows = statement.query([])?;
        let mut result = Vec::new();
        while let Some(row) = rows.next()? {
            let id: i64 = row.get(0)?;
            let account_id: i64 = row.get(1)?;
            let username: String = row.get(2)?;
            let name: String = row.get(3)?;
            let region: String = row.get(4)?;
            let x: Option<i64> = row.get(5)?;
            let z: Option<i64> = row.get(6)?;
            let height: Option<i64> = row.get(7)?;
            let snapshot: Option<String> = row.get(12)?;
            let role: String = row.get(13)?;
            let bag = parse_bag(snapshot.as_deref())?;
            let mut item = Map::new();
            item.insert("character_id".to_string(), json!(id));
            item.insert("account_id".to_string(), json!(account_id));
            item.insert("username".to_string(), json!(username));
            item.insert("name".to_string(), json!(name));
            item.insert("role".to_string(), json!(role));
            item.insert("suspended".to_string(), json!(row.get::<_, bool>(14)?));
            item.insert(
                "account_suspended".to_string(),
                json!(row.get::<_, bool>(15)?),
            );
            item.insert("region".to_string(), json!(region));
            item.insert(
                "x".to_string(),
                x.map(|value| json!(value as f64 / 1000.0))
                    .unwrap_or(Value::Null),
            );
            item.insert(
                "z".to_string(),
                z.map(|value| json!(value as f64 / 1000.0))
                    .unwrap_or(Value::Null),
            );
            item.insert(
                "height".to_string(),
                height
                    .map(|value| json!(value as f64 / 1000.0))
                    .unwrap_or(Value::Null),
            );
            item.insert("gold".to_string(), json!(balance(&bag, "gold")?));
            item.insert("bank_gold".to_string(), json!(balance(&bag, "bank_gold")?));
            result.push(Value::Object(item));
        }
        Ok(result)
    }

    /// Open auction orders of a character, for the dashboard.
    pub fn open_orders(&self, character: i64) -> anyhow::Result<Vec<Value>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT id,item_key,tier,sell,remaining,price FROM auction_orders
             WHERE status='OPEN' AND owner=?1 ORDER BY id",
        )?;
        let rows = statement.query_map([character], |row| {
            Ok(json!({
                "id": row.get::<_, i64>(0)?,
                "key": row.get::<_, String>(1)?,
                "tier": row.get::<_, i64>(2)?,
                "sell": row.get::<_, bool>(3)?,
                "count": row.get::<_, i64>(4)?,
                "price": row.get::<_, i64>(5)?,
            }))
        })?;
        Ok(rows.collect::<Result<Vec<_>, _>>()?)
    }

    /// One character for `/api/character`. Returns null when the id is unknown.
    pub fn dashboard_character(&self, id: i64) -> anyhow::Result<Value> {
        let connection = self.connect()?;
        let row = connection
            .query_row(
                "SELECT c.id,c.account_id,a.username,c.name,c.region,c.x,c.z,c.height,c.end_x,c.end_z,c.end_height,c.progress,
                        i.snapshot,co.state combat
                 FROM characters c JOIN accounts a ON a.id=c.account_id
                 LEFT JOIN character_inventory i ON i.character_id=c.id
                 LEFT JOIN character_combat co ON co.character_id=c.id WHERE c.id=?1",
                [id],
                |row| {
                    let character_id: i64 = row.get(0)?;
                    let account_id: i64 = row.get(1)?;
                    let username: String = row.get(2)?;
                    let name: String = row.get(3)?;
                    let region: String = row.get(4)?;
                    let x: Option<i64> = row.get(5)?;
                    let z: Option<i64> = row.get(6)?;
                    let height: Option<i64> = row.get(7)?;
                    let inventory: Option<String> = row.get(12)?;
                    let combat: Option<String> = row.get(13)?;
                    Ok((
                        character_id,
                        account_id,
                        username,
                        name,
                        region,
                        x,
                        z,
                        height,
                        inventory,
                        combat,
                    ))
                },
            )
            .optional()?;
        let Some((
            character_id,
            account_id,
            username,
            name,
            region,
            x,
            z,
            height,
            inventory,
            combat,
        )) = row
        else {
            return Ok(Value::Null);
        };

        let position = match x {
            Some(x) => json!({
                "x": x as f64 / 1000.0,
                "z": z.unwrap_or(0) as f64 / 1000.0,
                "height": height.unwrap_or(0) as f64 / 1000.0,
            }),
            None => Value::Null,
        };
        let inventory = match inventory {
            None => json!({}),
            Some(snapshot) => {
                let value: Value = serde_json::from_str(&snapshot)
                    .with_context(|| format!("reading inventory JSON for character {id}"))?;
                if !value.is_object() {
                    bail!("Inventory snapshot is not an object for character {id}");
                }
                value
            }
        };
        let mut result = Map::new();
        result.insert("character_id".to_string(), json!(character_id));
        result.insert("account_id".to_string(), json!(account_id));
        result.insert("username".to_string(), json!(username));
        result.insert("name".to_string(), json!(name));
        result.insert("region".to_string(), json!(region));
        result.insert("position".to_string(), position);
        result.insert("inventory".to_string(), inventory);
        result.insert(
            "combat".to_string(),
            combat.map(Value::String).unwrap_or(Value::Null),
        );
        Ok(Value::Object(result))
    }

    /// The 1v1 ladder.
    pub fn arena_ranking(&self) -> anyhow::Result<Vec<Ranking>> {
        self.arena_team_ranking(1)
    }

    /// The ladder for one team size. 1v1 has a table of its own.
    pub fn arena_team_ranking(&self, size: usize) -> anyhow::Result<Vec<Ranking>> {
        let connection = self.connect()?;
        let table = if size == 1 {
            "(SELECT 1 size,* FROM arena_rank)"
        } else {
            "arena_team_rank"
        };
        let mut statement = connection.prepare(&format!(
            "SELECT c.name,r.rating,r.wins,r.losses,r.draws FROM {table} r
             JOIN characters c ON c.id=r.character_id JOIN accounts a ON a.id=c.account_id
             WHERE a.role<>'bot' AND r.size=?1 ORDER BY rating DESC,wins DESC,c.id LIMIT 50"
        ))?;
        let rows = statement.query_map([size as i64], |row| {
            Ok(Ranking {
                name: row.get(0)?,
                rating: row.get(1)?,
                wins: row.get(2)?,
                losses: row.get(3)?,
                draws: row.get(4)?,
            })
        })?;
        Ok(rows.collect::<Result<Vec<_>, _>>()?)
    }

    /// The best survival attempts: most damage, then longest alive, then most
    /// kills. An older attempt keeps its place against an equal newer one.
    pub fn survival_ranking(&self) -> anyhow::Result<Vec<SurvivalScore>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT c.name,s.damage,s.survival_ms,s.kills,s.gear FROM survival_runs s
             JOIN characters c ON c.id=s.character_id
             ORDER BY s.damage DESC,s.survival_ms DESC,s.kills DESC,s.id LIMIT 50",
        )?;
        let rows = statement.query_map([], |row| {
            Ok(SurvivalScore {
                name: row.get(0)?,
                damage: row.get(1)?,
                survival_ms: row.get(2)?,
                kills: row.get(3)?,
                gear: serde_json::from_str(&row.get::<_, String>(4)?).unwrap_or_default(),
            })
        })?;
        Ok(rows.collect::<Result<Vec<_>, _>>()?)
    }

    /// Submit a finished survival run and keep the best 50. Returns its place,
    /// or nothing when it did not make the list. Bots never enter it.
    pub fn submit_survival(
        &self,
        character: i64,
        damage: i64,
        survival_ms: i64,
        kills: i64,
        gear: &[WornItem],
        now_ms: i64,
    ) -> anyhow::Result<Option<u8>> {
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        let added = transaction.execute(
            "INSERT INTO survival_runs(character_id,damage,survival_ms,kills,gear,finished_ms)
             SELECT c.id,?2,?3,?4,?5,?6 FROM characters c JOIN accounts a ON a.id=c.account_id
             WHERE c.id=?1 AND a.role<>'bot'",
            params![
                character,
                damage,
                survival_ms,
                kills,
                serde_json::to_string(gear)?,
                now_ms
            ],
        )?;
        if added == 0 {
            return Ok(None);
        }
        let run = transaction.last_insert_rowid();
        let best: Vec<i64> = transaction
            .prepare(
                "SELECT id FROM survival_runs
                 ORDER BY damage DESC,survival_ms DESC,kills DESC,id LIMIT 50",
            )?
            .query_map([], |row| row.get(0))?
            .collect::<Result<_, _>>()?;
        transaction.execute(
            "DELETE FROM survival_runs WHERE id NOT IN (
                SELECT id FROM survival_runs
                ORDER BY damage DESC,survival_ms DESC,kills DESC,id LIMIT 50)",
            [],
        )?;
        transaction.commit()?;
        Ok(best
            .iter()
            .position(|id| *id == run)
            .map(|index| index as u8 + 1))
    }

    /// Wealth ranking for the public website: gold carried, gold in the bank,
    /// and gold reserved by open auction bids, so placing a bid costs no rank.
    pub fn gold_ranking(&self) -> anyhow::Result<Vec<Wealth>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT c.name,
                    CAST(coalesce(i.snapshot->>'gold',0) AS INTEGER)
                    +CAST(coalesce(i.snapshot->>'bank_gold',0) AS INTEGER)
                    +coalesce(b.reserved,0) total
             FROM characters c JOIN character_inventory i ON i.character_id=c.id
             JOIN accounts a ON a.id=c.account_id AND a.role<>'bot'
             LEFT JOIN (SELECT owner,sum(remaining*price) reserved FROM auction_orders
                        WHERE status='OPEN' AND sell=0 GROUP BY owner) b ON b.owner=c.id
             WHERE total>0 ORDER BY total DESC,c.id LIMIT 50",
        )?;
        let rows = statement.query_map([], |row| {
            Ok(Wealth {
                name: row.get(0)?,
                gold: row.get(1)?,
            })
        })?;
        Ok(rows.collect::<Result<Vec<_>, _>>()?)
    }

    /// Rate a match between two teams of the same size. Each size has its own
    /// ratings. The average of a team counts, and its members gain or lose alike.
    pub fn rate_arena(&self, a: &[i64], b: &[i64], result: i64) -> anyhow::Result<()> {
        let size = a.len();
        let (table, only) = if size == 1 {
            ("arena_rank", "")
        } else {
            ("arena_team_rank", " AND size=?2")
        };
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        let mut gap: i64 = 0;
        for (team, sign) in [(a, -1), (b, 1)] {
            for id in team {
                if size == 1 {
                    transaction.execute(
                        "INSERT OR IGNORE INTO arena_rank(character_id) VALUES(?1)",
                        [id],
                    )?;
                } else {
                    transaction.execute(
                        "INSERT OR IGNORE INTO arena_team_rank(character_id,size) VALUES(?1,?2)",
                        params![id, size as i64],
                    )?;
                }
                let rating: i64 = transaction.query_row(
                    &format!("SELECT rating FROM {table} WHERE character_id=?1 AND ?2=?2{only}"),
                    params![id, size as i64],
                    |row| row.get(0),
                )?;
                gap += sign * rating;
            }
        }
        let gap = gap as f64 / size as f64;
        let delta = (32.0 * (((1 + result) as f64) * 0.5 - 1.0 / (1.0 + 10f64.powf(gap / 400.0)))
            + 0.5)
            .floor() as i64;
        for (team, sign) in [(a, 1), (b, -1)] {
            let score = sign * result;
            for id in team {
                transaction.execute(
                    &format!(
                        "UPDATE {table} SET rating=rating+?3, wins=wins+?4, losses=losses+?5, draws=draws+?6
                         WHERE character_id=?1 AND ?2=?2{only}"
                    ),
                    params![
                        id,
                        size as i64,
                        sign * delta,
                        i64::from(score > 0),
                        i64::from(score < 0),
                        i64::from(score == 0),
                    ],
                )?;
            }
        }
        transaction.commit()?;
        Ok(())
    }

    pub fn chat_history(
        &self,
        channel: &str,
        user: &str,
        before: i64,
    ) -> anyhow::Result<Vec<ChatRow>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT id,sent_ms,character_id,sender,region,channel,recipient,message FROM chat_log
             WHERE id < ?1 AND (?2='' OR channel=?3)
               AND (?4='' OR sender=?5 COLLATE NOCASE OR recipient=?6 COLLATE NOCASE)
             ORDER BY id DESC LIMIT 101",
        )?;
        let before = if before > 0 { before } else { i64::MAX };
        let rows =
            statement.query_map(params![before, channel, channel, user, user, user], |row| {
                Ok(ChatRow {
                    id: row.get(0)?,
                    sent_ms: row.get(1)?,
                    character: row.get(2)?,
                    sender: row.get(3)?,
                    region: row.get(4)?,
                    channel: row.get(5)?,
                    recipient: row.get(6)?,
                    message: row.get(7)?,
                })
            })?;
        Ok(rows.collect::<Result<Vec<_>, _>>()?)
    }

    pub fn dashboard_log(
        &self,
        table: &str,
        character_id: i64,
        limit: i64,
    ) -> anyhow::Result<Vec<Value>> {
        if !matches!(table, "character_action_log" | "gold_ledger") {
            bail!("unknown dashboard log table");
        }
        let sql = if character_id > 0 {
            format!("SELECT * FROM {table} WHERE character_id=?1 ORDER BY id DESC LIMIT ?2")
        } else {
            format!("SELECT * FROM {table} ORDER BY id DESC LIMIT ?1")
        };
        let connection = self.connect()?;
        let mut statement = connection.prepare(&sql)?;
        let limit = limit.clamp(1, 200);
        let mut result = Vec::new();
        let mut rows = if character_id > 0 {
            statement.query(params![character_id, limit])?
        } else {
            statement.query([limit])?
        };
        while let Some(row) = rows.next()? {
            let mut item = Map::new();
            item.insert("id".to_string(), json!(row.get::<_, i64>(0)?));
            item.insert("character_id".to_string(), json!(row.get::<_, i64>(1)?));
            if table == "gold_ledger" {
                item.insert("currency".to_string(), json!(row.get::<_, String>(2)?));
                item.insert("delta".to_string(), json!(row.get::<_, i64>(3)?));
                item.insert("balance_after".to_string(), json!(row.get::<_, i64>(4)?));
                item.insert("reason".to_string(), json!(row.get::<_, String>(5)?));
                item.insert("created_at".to_string(), json!(row.get::<_, i64>(6)?));
            } else {
                item.insert("action".to_string(), json!(row.get::<_, String>(2)?));
                item.insert("details".to_string(), json!(row.get::<_, String>(3)?));
                item.insert("created_at".to_string(), json!(row.get::<_, i64>(4)?));
            }
            result.push(Value::Object(item));
        }
        Ok(result)
    }

    pub fn create_admin_account(
        &self,
        username: &str,
        password: Option<&str>,
        character_name: Option<&str>,
    ) -> anyhow::Result<i64> {
        let Some(password) = password else {
            return Ok(0);
        };
        if !valid_name(username) || is_blank(password) || password.encode_utf16().count() > 128 {
            return Ok(0);
        }
        let name = match character_name {
            Some(value) if !is_blank(value) => value.trim(),
            _ => username,
        };
        if !valid_name(name) {
            return Ok(0);
        }
        let password_hash = security::hash(password)?;
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        let inserted = transaction.execute(
            "INSERT OR IGNORE INTO accounts(username,password) VALUES(?1,?2)",
            params![username, password_hash],
        )?;
        if inserted != 1 {
            transaction.rollback()?;
            return Ok(0);
        }
        let id: i64 = transaction
            .query_row(
                "SELECT id FROM accounts WHERE username=?1",
                [username],
                |row| row.get(0),
            )
            .optional()?
            .ok_or_else(|| anyhow::anyhow!("Created account missing"))?;
        insert_character(&transaction, id, name, "town", 0)?;
        transaction.commit()?;
        Ok(id)
    }

    /// Find or create the account and only character of a bot, with `bag` as its
    /// first inventory. A bot starts, and comes back to life, in the home town
    /// of its group. Returns 0 when the name is invalid or a person has it.
    pub fn bot_account(&self, name: &str, look: i32, bag: &str) -> anyhow::Result<i64> {
        if !valid_name(name) || !valid_look(look) {
            return Ok(0);
        }
        let home = self.bot_home(name)?;
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        let known: Option<(i64, String)> = transaction
            .query_row(
                "SELECT id,role FROM accounts WHERE username=?1",
                [name],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .optional()?;
        if let Some((id, role)) = known {
            if role != BOT {
                return Ok(0);
            }
            // Its group may live elsewhere than the one it was in before.
            transaction.execute(
                "UPDATE characters SET home_city=?1 WHERE account_id=?2 AND home_city<>?1",
                params![home, id],
            )?;
            transaction.commit()?;
            return Ok(id);
        }
        // An empty hash never verifies, so no password opens this account.
        let id: i64 = transaction.query_row(
            "INSERT INTO accounts(username,password,role) VALUES(?1,'',?2) RETURNING id",
            params![name, BOT],
            |row| row.get(0),
        )?;
        insert_character(&transaction, id, name, &home, look)?;
        transaction.execute(
            "INSERT INTO character_inventory SELECT id,0,?1 FROM characters WHERE account_id=?2",
            params![bag, id],
        )?;
        transaction.commit()?;
        Ok(id)
    }

    pub fn record_chat(&self, entry: &ChatEntry<'_>) -> anyhow::Result<()> {
        self.connect()?.execute(
            "INSERT INTO chat_log(sent_ms,account_id,character_id,sender,region,channel,recipient,message)
             VALUES(?1,?2,?3,?4,?5,?6,?7,?8)",
            params![
                entry.now,
                entry.account,
                entry.character,
                entry.sender,
                entry.region,
                entry.channel,
                entry.recipient,
                entry.message
            ],
        )?;
        Ok(())
    }

    /// Create an account, returning 0 for every rejected registration just as
    /// the Java method does. Runs PBKDF2 inline; the dispatcher's login event
    /// calls it from its auth worker.
    /// Look up an account password hash without running PBKDF2. The caller
    /// verifies the password off the simulation thread.
    pub fn account_credentials(&self, user: &str) -> anyhow::Result<Option<(i64, String)>> {
        let connection = self.connect()?;
        Ok(connection
            .query_row(
                "SELECT id,password FROM accounts WHERE username=?1",
                [user],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .optional()?)
    }

    /// Register an account with an already-computed password hash.
    pub fn register_account_hash(
        &self,
        user: &str,
        password_hash: &str,
        choose_first_hero: bool,
    ) -> anyhow::Result<i64> {
        if !valid_name(user) || password_hash.is_empty() {
            return Ok(0);
        }
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        let inserted = transaction.execute(
            "INSERT OR IGNORE INTO accounts(username,password) VALUES(?1,?2)",
            params![user, password_hash],
        )?;
        if inserted == 0 {
            transaction.rollback()?;
            return Ok(0);
        }
        let id: Option<i64> = transaction
            .query_row("SELECT id FROM accounts WHERE username=?1", [user], |row| {
                row.get(0)
            })
            .optional()?;
        let Some(id) = id else {
            transaction.rollback()?;
            return Ok(0);
        };
        if !choose_first_hero {
            insert_character(&transaction, id, user, "town", 0)?;
        }
        transaction.commit()?;
        Ok(id)
    }

    pub fn authenticate(
        &self,
        user: &str,
        password: &str,
        register: bool,
        choose_first_hero: bool,
    ) -> anyhow::Result<i64> {
        if !valid_name(user) || is_blank(password) || password.encode_utf16().count() > 128 {
            return Ok(0);
        }
        if register {
            let password_hash = security::hash(password)?;
            self.register_account_hash(user, &password_hash, choose_first_hero)
        } else {
            let Some((id, stored)) = self.account_credentials(user)? else {
                return Ok(0);
            };
            Ok(if security::verify(password, &stored) {
                id
            } else {
                0
            })
        }
    }

    /// Create a character. Only town and desert are starting regions.
    pub fn create(
        &self,
        account: i64,
        name: &str,
        region: &str,
        look: i32,
    ) -> anyhow::Result<bool> {
        if !valid_look(look)
            || !valid_name(name)
            || !matches!(region, "town" | "desert")
            || self.list(account)?.len() >= 8
        {
            return Ok(false);
        }
        let connection = self.connect()?;
        insert_character(&connection, account, name, region, look)
    }

    pub fn roster(&self, account: i64) -> anyhow::Result<Vec<RosterEntry>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare(
            "SELECT c.id,c.name,c.region,i.snapshot,c.look FROM characters c
             LEFT JOIN character_inventory i ON i.character_id=c.id
             WHERE c.account_id=?1 ORDER BY c.id",
        )?;
        let rows = statement.query_map([account], |row| {
            Ok(RosterEntry {
                id: row.get(0)?,
                name: row.get(1)?,
                region: row.get(2)?,
                inventory: row.get(3)?,
                look: row.get(4)?,
            })
        })?;
        Ok(rows.collect::<Result<Vec<_>, _>>()?)
    }

    pub fn list(&self, account: i64) -> anyhow::Result<Vec<Hero>> {
        let connection = self.connect()?;
        let mut statement =
            connection.prepare("SELECT * FROM characters WHERE account_id=?1 ORDER BY id")?;
        let rows = statement.query_map([account], |row| {
            let id: i64 = row.get("id")?;
            let name: String = row.get("name")?;
            let region: String = row.get("region")?;
            let x: Option<i64> = row.get("x")?;
            let look: i32 = row.get("look")?;
            let location = x.map(|_| {
                let z: i64 = row.get("z").unwrap_or_default();
                let height: i64 = row.get("height").unwrap_or_default();
                let end_x: i64 = row.get("end_x").unwrap_or_default();
                let end_z: i64 = row.get("end_z").unwrap_or_default();
                let end_height: i64 = row.get("end_height").unwrap_or_default();
                let progress: i64 = row.get("progress").unwrap_or_default();
                Location {
                    start: Point {
                        x: x.unwrap_or_default() as i32,
                        y: z as i32,
                        height: height as i32,
                    },
                    end: Point {
                        x: end_x as i32,
                        y: end_z as i32,
                        height: end_height as i32,
                    },
                    progress: progress as i32,
                }
            });
            Ok(Hero {
                home_city: row.get("home_city")?,
                id,
                name,
                region,
                location,
                look,
            })
        })?;
        Ok(rows.collect::<Result<Vec<_>, _>>()?)
    }

    /// Move a character into a region and persist both navigation anchors.
    pub fn travel(
        &self,
        id: i64,
        origin: &str,
        destination: &str,
        arrival: Point,
    ) -> anyhow::Result<()> {
        let connection = self.connect()?;
        let changed = connection.execute(
            "UPDATE characters SET region=?1, x=?2,z=?3,height=?4,end_x=?5,end_z=?6,end_height=?7,progress=0
             WHERE id=?8 AND region=?9",
            params![
                destination,
                arrival.x,
                arrival.y,
                arrival.height,
                arrival.x,
                arrival.y,
                arrival.height,
                id,
                origin,
            ],
        )?;
        if changed != 1 {
            bail!("Character region changed before travel");
        }
        Ok(())
    }

    pub fn combat(&self, id: i64) -> anyhow::Result<Option<String>> {
        let connection = self.connect()?;
        Ok(connection
            .query_row(
                "SELECT state FROM character_combat WHERE character_id=?1",
                [id],
                |row| row.get(0),
            )
            .optional()?)
    }

    /// Persist positions and combat state in one transaction. An empty pair of
    /// maps is a no-op.
    pub fn save(
        &self,
        locations: &std::collections::HashMap<i64, Location>,
        combat: &std::collections::HashMap<i64, String>,
    ) -> anyhow::Result<()> {
        if locations.is_empty() && combat.is_empty() {
            return Ok(());
        }
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        for (id, location) in locations {
            let changed = transaction.execute(
                "UPDATE characters SET x=?1,z=?2,height=?3,end_x=?4,end_z=?5,end_height=?6,progress=?7 WHERE id=?8",
                params![
                    location.start.x,
                    location.start.y,
                    location.start.height,
                    location.end.x,
                    location.end.y,
                    location.end.height,
                    location.progress,
                    id,
                ],
            )?;
            if changed != 1 {
                bail!("Character missing during save");
            }
        }
        for (id, state) in combat {
            transaction.execute(
                "INSERT OR REPLACE INTO character_combat(character_id,state) VALUES(?1,?2)",
                params![id, state],
            )?;
        }
        transaction.commit()?;
        Ok(())
    }
}

/// Account name of a character. The connection may be a transaction so
/// `ItemHistory` and the market see uncommitted ownership changes.
pub(crate) fn username(connection: &Connection, id: i64) -> anyhow::Result<String> {
    connection
        .query_row(
            "SELECT username FROM characters JOIN accounts ON accounts.id=account_id WHERE characters.id=?1",
            [id],
            |row| row.get(0),
        )
        .optional()?
        .ok_or_else(|| anyhow::anyhow!("Missing owner"))
}

/// The name that crafted items carry.
pub(crate) fn character_name(connection: &Connection, id: i64) -> anyhow::Result<String> {
    connection
        .query_row("SELECT name FROM characters WHERE id=?1", [id], |row| {
            row.get(0)
        })
        .optional()?
        .ok_or_else(|| anyhow::anyhow!("Missing character"))
}

/// The conditional inventory write from Java. The caller owns the transaction.
pub(crate) fn save_inventory_tx(
    connection: &Connection,
    id: i64,
    revision: i64,
    snapshot: &str,
    reason: &str,
) -> anyhow::Result<bool> {
    let old: Option<String> = connection
        .query_row(
            "SELECT snapshot FROM character_inventory WHERE character_id=?1 AND revision=?2",
            params![id, revision],
            |row| row.get(0),
        )
        .optional()?;
    let Some(old) = old else {
        return Ok(false);
    };
    let changed = connection.execute(
        "UPDATE character_inventory SET revision=revision+1,snapshot=?1
         WHERE character_id=?2 AND revision=?3",
        params![snapshot, id, revision],
    )?;
    if changed != 1 {
        return Ok(false);
    }
    let now = crate::clock::now_ms();
    connection.execute(
        "INSERT INTO character_action_log(character_id,action,details,created_at) VALUES(?1,?2,?3,?4)",
        params![id, reason, reason.replace('_', " "), now],
    )?;
    let before = parse_bag(Some(&old))?;
    let after = parse_bag(Some(snapshot))?;
    item_history::save(connection, id, &before, &after, reason, now)?;
    let gold = balance(&after, "gold")?;
    let bank_gold = balance(&after, "bank_gold")?;
    insert_ledger(
        connection,
        id,
        "gold",
        gold - balance(&before, "gold")?,
        gold,
        reason,
        now,
    )?;
    insert_ledger(
        connection,
        id,
        "bank_gold",
        bank_gold - balance(&before, "bank_gold")?,
        bank_gold,
        reason,
        now,
    )?;
    Ok(true)
}

fn insert_ledger(
    connection: &Connection,
    id: i64,
    currency: &str,
    delta: i64,
    balance: i64,
    reason: &str,
    now: i64,
) -> anyhow::Result<()> {
    if delta == 0 {
        return Ok(());
    }
    connection.execute(
        "INSERT INTO gold_ledger(character_id,currency,delta,balance_after,reason,created_at)
         VALUES(?1,?2,?3,?4,?5,?6)",
        params![id, currency, delta, balance, reason, now],
    )?;
    Ok(())
}

/// Java `PlayerStore.validName`.
pub fn valid_name(name: &str) -> bool {
    (3..=24).contains(&name.len())
        && name
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_')
}

/// Four bits per feature, least significant first. Matches `hero_style.gd`
/// and the Java `LOOK_COUNTS` table.
pub fn valid_look(look: i32) -> bool {
    let mut bits = look as u32;
    for count in LOOK_COUNTS {
        if (bits & 15) >= count {
            return false;
        }
        bits >>= 4;
    }
    true
}

fn is_blank(value: &str) -> bool {
    value.trim().is_empty()
}

fn insert_character(
    connection: &Connection,
    account: i64,
    name: &str,
    region: &str,
    look: i32,
) -> anyhow::Result<bool> {
    let changed = connection.execute(
        "INSERT OR IGNORE INTO characters(account_id,name,region,home_city,look) VALUES(?1,?2,?3,?3,?4)",
        params![account, name, region, look],
    )?;
    Ok(changed == 1)
}

/// Gson `JsonObject.getAsLong` for the bag's gold fields.
fn balance(bag: &Value, field: &str) -> anyhow::Result<i64> {
    let Some(value) = bag.get(field) else {
        return Ok(0);
    };
    if value.is_null() {
        return Ok(0);
    }
    if let Some(number) = value.as_number() {
        if let Some(integer) = number.as_i64() {
            return Ok(integer);
        }
        if let Some(integer) = number.as_u64() {
            return Ok(integer as i64);
        }
        return Ok(number.as_f64().unwrap_or(0.0) as i64);
    }
    if let Some(text) = value.as_str() {
        return text
            .parse::<i64>()
            .with_context(|| format!("balance {field} is not an integer"));
    }
    bail!("balance {field} is not a number")
}

fn parse_bag(snapshot: Option<&str>) -> anyhow::Result<Value> {
    match snapshot {
        None => Ok(json!({})),
        Some(snapshot) => {
            let value: Value = serde_json::from_str(snapshot)
                .with_context(|| "reading inventory snapshot as JSON")?;
            if !value.is_object() {
                bail!("Inventory snapshot is not an object");
            }
            Ok(value)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashMap;

    fn store() -> (tempfile::TempDir, Store) {
        let directory = tempfile::tempdir().unwrap();
        let store = Store::open(directory.path().join("mmo.sqlite")).unwrap();
        (directory, store)
    }

    fn register(store: &Store, user: &str) -> i64 {
        let account = store.authenticate(user, "secret", true, false).unwrap();
        assert!(account > 0);
        account
    }

    #[test]
    fn account_and_character_flow() {
        let (_directory, store) = store();
        let account = register(&store, "Tester");
        assert_eq!(
            store
                .authenticate("Tester", "secret", false, false)
                .unwrap(),
            account
        );
        assert_eq!(
            store
                .authenticate("tester", "secret", false, false)
                .unwrap(),
            account
        );
        assert_eq!(
            store.authenticate("Tester", "wrong", false, false).unwrap(),
            0
        );
        assert_eq!(
            store.authenticate("Tester", "secret", true, false).unwrap(),
            0
        );
        assert_eq!(store.authenticate("ab", "secret", true, false).unwrap(), 0);
        assert_eq!(store.authenticate("Tester", " ", true, false).unwrap(), 0);

        let heroes = store.list(account).unwrap();
        assert_eq!(heroes.len(), 1);
        assert_eq!(heroes[0].name, "Tester");
        assert_eq!(heroes[0].region, "town");
        assert!(heroes[0].location.is_none());

        assert!(store.create(account, "Second", "desert", 0).unwrap());
        assert!(!store.create(account, "Second", "town", 0).unwrap());
        assert!(!store.create(account, "Third", "wetlands", 0).unwrap());
        assert!(!store.create(account, "x", "town", 0).unwrap());
        assert!(store.create(account, "Looked", "town", 0x32).unwrap());
        assert!(!store.create(account, "BadLook", "town", 5).unwrap());
        assert_eq!(store.list(account).unwrap().len(), 3);
        assert_eq!(store.roster(account).unwrap().len(), 3);
    }

    #[test]
    fn registration_without_first_hero_leaves_no_character() {
        let (_directory, store) = store();
        let account = store.authenticate("NoHero", "secret", true, true).unwrap();
        assert!(account > 0);
        assert!(store.list(account).unwrap().is_empty());
    }

    #[test]
    fn character_limit_is_eight() {
        let (_directory, store) = store();
        let account = register(&store, "Collector");
        for index in 0..7 {
            assert!(
                store
                    .create(account, &format!("Hero{index:02}"), "town", 0)
                    .unwrap()
            );
        }
        assert_eq!(store.list(account).unwrap().len(), 8);
        assert!(!store.create(account, "Hero99", "town", 0).unwrap());
    }

    #[test]
    fn inventory_seeds_once_and_keeps_snapshot() {
        let (_directory, store) = store();
        let account = register(&store, "Bagger");
        let hero = store.list(account).unwrap()[0].id;
        assert_eq!(
            store.inventory(hero, r#"{"gold":0}"#).unwrap(),
            r#"{"gold":0}"#
        );
        let connection = store.connect().unwrap();
        connection
            .execute(
                "UPDATE character_inventory SET snapshot=?1 WHERE character_id=?2",
                params![r#"{"gold":9}"#, hero],
            )
            .unwrap();
        assert_eq!(
            store.inventory(hero, r#"{"gold":0}"#).unwrap(),
            r#"{"gold":9}"#
        );
    }

    #[test]
    fn dashboard_character_matches_java_shape() {
        let (_directory, store) = store();
        let account = register(&store, "Dash");
        let hero = store.list(account).unwrap()[0].id;
        store
            .travel(
                hero,
                "town",
                "wetlands",
                Point {
                    x: 1500,
                    y: -2500,
                    height: 100,
                },
            )
            .unwrap();
        store
            .save(
                &HashMap::from([(
                    hero,
                    Location {
                        start: Point {
                            x: 1500,
                            y: -2500,
                            height: 100,
                        },
                        end: Point {
                            x: 2000,
                            y: -3000,
                            height: 0,
                        },
                        progress: 400,
                    },
                )]),
                &HashMap::from([(hero, "{\"hp\":5}".to_string())]),
            )
            .unwrap();
        store
            .inventory(hero, r#"{"gold":12,"bank_gold":4}"#)
            .unwrap();

        let character = store.dashboard_character(hero).unwrap();
        assert_eq!(character["character_id"], hero);
        assert_eq!(character["account_id"], account);
        assert_eq!(character["username"], "Dash");
        assert_eq!(character["name"], "Dash");
        assert_eq!(character["region"], "wetlands");
        assert_eq!(character["position"]["x"], 1.5);
        assert_eq!(character["position"]["z"], -2.5);
        assert_eq!(character["position"]["height"], 0.1);
        assert_eq!(character["inventory"]["gold"], 12);
        assert_eq!(character["combat"], "{\"hp\":5}");
        assert!(store.dashboard_character(9999).unwrap().is_null());

        let players = store.dashboard_characters().unwrap();
        assert_eq!(players.len(), 1);
        assert_eq!(players[0]["x"], 1.5);
        assert_eq!(players[0]["gold"], 12);
        assert_eq!(players[0]["bank_gold"], 4);
    }

    #[test]
    fn travel_requires_the_expected_origin() {
        let (_directory, store) = store();
        let account = register(&store, "Traveler");
        let hero = store.list(account).unwrap()[0].id;
        store
            .travel(
                hero,
                "town",
                "wetlands",
                Point {
                    x: 1,
                    y: 2,
                    height: 3,
                },
            )
            .unwrap();
        let error = store
            .travel(
                hero,
                "town",
                "desert",
                Point {
                    x: 4,
                    y: 5,
                    height: 6,
                },
            )
            .unwrap_err();
        assert!(
            error
                .to_string()
                .contains("Character region changed before travel")
        );
        let hero = &store.list(account).unwrap()[0];
        let location = hero.location.as_ref().unwrap();
        assert_eq!(
            location.start,
            Point {
                x: 1,
                y: 2,
                height: 3
            }
        );
        assert_eq!(
            location.end,
            Point {
                x: 1,
                y: 2,
                height: 3
            }
        );
        assert_eq!(location.progress, 0);
    }

    #[test]
    fn gold_ranking_counts_bag_bank_and_open_bids() {
        let (_directory, store) = store();
        let hero = |name: &str, bag: &str| {
            let id = store.list(register(&store, name)).unwrap()[0].id;
            store.inventory(id, bag).unwrap();
            id
        };
        hero("Carrier", r#"{"gold":70}"#);
        hero("Banker", r#"{"gold":5,"bank_gold":95}"#);
        let bidder = hero("Bidder", r#"{"gold":1,"bank_gold":0}"#);
        hero("Broke", r#"{"gold":0}"#);
        let connection = store.connect().unwrap();
        // Only the open bid holds gold. Listings and closed bids do not.
        for (sell, remaining, status) in [(0, 3, "OPEN"), (1, 9, "OPEN"), (0, 9, "CANCELLED")] {
            connection
                .execute(
                    "INSERT INTO auction_orders(owner,item_key,tier,sell,remaining,price,uid,definition,status)
                     VALUES(?1,'wood',1,?2,?3,50,0,1,?4)",
                    params![bidder, sell, remaining, status],
                )
                .unwrap();
        }
        let ranking: Vec<_> = store
            .gold_ranking()
            .unwrap()
            .into_iter()
            .map(|row| (row.name, row.gold))
            .collect();
        let expected = [("Bidder", 151), ("Banker", 100), ("Carrier", 70)];
        assert_eq!(
            ranking,
            expected.map(|(name, gold)| (name.to_string(), gold))
        );
    }

    #[test]
    fn arena_rating_uses_the_java_formula() {
        let (_directory, store) = store();
        let first = register(&store, "Fighter");
        let second = register(&store, "Rival");
        let a = store.list(first).unwrap()[0].id;
        let b = store.list(second).unwrap()[0].id;

        store.rate_arena(&[a], &[b], 1).unwrap();
        let ranking = store.arena_ranking().unwrap();
        assert_eq!(ranking.len(), 2);
        assert_eq!(ranking[0].name, "Fighter");
        assert_eq!(ranking[0].rating, 1016);
        assert_eq!(ranking[0].wins, 1);
        assert_eq!(ranking[0].losses, 0);
        assert_eq!(ranking[1].name, "Rival");
        assert_eq!(ranking[1].rating, 984);
        assert_eq!(ranking[1].losses, 1);

        store.rate_arena(&[a], &[b], 0).unwrap();
        let ranking = store.arena_ranking().unwrap();
        assert_eq!(ranking[0].rating, 1015);
        assert_eq!(ranking[0].draws, 1);
        assert_eq!(ranking[1].rating, 985);
        assert_eq!(ranking[1].draws, 1);
    }

    #[test]
    fn survival_ranking_keeps_the_best_fifty_attempts() {
        let (_directory, store) = store();
        let account = register(&store, "Runner");
        let hero = store.list(account).unwrap()[0].id;
        let gear = vec![WornItem {
            slot: "main_hand".to_string(),
            key: "katana".to_string(),
            tier: 3,
        }];
        let submit = |damage, ms, kills| {
            store
                .submit_survival(hero, damage, ms, kills, &gear, 5)
                .unwrap()
        };
        assert_eq!(submit(500, 60_000, 3), Some(1));
        assert_eq!(
            submit(500, 60_000, 4),
            Some(1),
            "kills break the second tie"
        );
        assert_eq!(submit(500, 50_000, 9), Some(3), "time breaks the first tie");
        assert_eq!(submit(500, 60_000, 4), Some(2), "the older run stays ahead");
        assert_eq!(submit(900, 10, 0), Some(1));
        let ranking = store.survival_ranking().unwrap();
        assert_eq!(ranking.len(), 5);
        assert_eq!(ranking[0].name, "Runner");
        assert_eq!(ranking[0].damage, 900);
        assert_eq!(ranking[0].gear, gear);

        for damage in 1_000..1_045 {
            assert_eq!(submit(damage, 60_000, 1), Some(1));
        }
        assert_eq!(submit(499, 60_000, 1), None);
        assert_eq!(submit(2_000, 60_000, 1), Some(1));
        let ranking = store.survival_ranking().unwrap();
        assert_eq!(ranking.len(), 50);
        assert_eq!(
            ranking[49].survival_ms, 60_000,
            "the lowest score dropped off"
        );
        assert_eq!(ranking[49].damage, 500);
        let kept: i64 = store
            .connect()
            .unwrap()
            .query_row("SELECT count(*) FROM survival_runs", [], |row| row.get(0))
            .unwrap();
        assert_eq!(kept, 50);

        store
            .connect()
            .unwrap()
            .execute("UPDATE accounts SET role='bot'", [])
            .unwrap();
        assert_eq!(submit(9_000, 60_000, 50), None);
        assert_eq!(store.survival_ranking().unwrap()[0].damage, 2_000);
    }

    #[test]
    fn chat_is_logged_and_filtered() {
        let (_directory, store) = store();
        let account = register(&store, "Talker");
        let hero = store.list(account).unwrap()[0].id;
        let entry = |channel: &'static str,
                     recipient: Option<&'static str>,
                     message: &'static str,
                     now: i64| ChatEntry {
            account,
            character: hero,
            sender: "Talker",
            region: "town",
            channel,
            recipient,
            message,
            now,
        };
        // Messages may follow each other as fast as someone types.
        for line in [
            entry("local", None, "hi", 1_000),
            entry("world", None, "hello", 1_000),
            entry("world", None, "again", 1_001),
            entry("world", Some("Bob"), "whisper", 11_000),
        ] {
            store.record_chat(&line).unwrap();
        }

        let history = store.chat_history("world", "", 0).unwrap();
        assert_eq!(history.len(), 3);
        assert_eq!(history[0].message, "whisper");
        assert_eq!(history[0].recipient.as_deref(), Some("Bob"));
        assert_eq!(history[1].message, "again");
        assert_eq!(store.chat_history("local", "talker", 0).unwrap().len(), 1);
        assert_eq!(store.chat_history("world", "bob", 0).unwrap().len(), 1);
        assert_eq!(store.chat_history("world", "nobody", 0).unwrap().len(), 0);
        assert_eq!(store.chat_history("", "", 2).unwrap().len(), 1);
    }

    #[test]
    fn quest_rows_and_counts() {
        let (_directory, store) = store();
        let account = register(&store, "Quester");
        let hero = store.list(account).unwrap()[0].id;
        assert!(store.accept_quest(hero, "intro", "{}", 2, 100).unwrap());
        assert!(!store.accept_quest(hero, "intro", "{}", 2, 100).unwrap());
        assert!(store.accept_quest(hero, "cave", "{}", 1, 200).unwrap());
        assert!(
            store
                .save_quest_progress(hero, "intro", r#"{"kills":3}"#, 3, 300)
                .unwrap()
        );
        let rows = store.quests(hero).unwrap();
        assert_eq!(rows.len(), 2);
        assert_eq!(rows[0].quest_id, "intro");
        assert_eq!(rows[0].progress, r#"{"kills":3}"#);
        assert_eq!(rows[0].definition_version, 3);
        assert_eq!(rows[0].updated_at, 300);
        assert_eq!(rows[0].completed_at, None);
        assert_eq!(rows[1].quest_id, "cave");
        assert_eq!(store.active_quest_counts().unwrap()["intro"], 1);
        assert_eq!(store.active_quest_players("intro").unwrap(), 1);
        assert_eq!(store.active_quest_players("missing").unwrap(), 0);
    }

    #[test]
    fn admin_account_creation_errors() {
        let (_directory, store) = store();
        assert_eq!(
            store.create_admin_account("ab", Some("x"), None).unwrap(),
            0
        );
        assert_eq!(
            store
                .create_admin_account("Valid", Some(" "), None)
                .unwrap(),
            0
        );
        assert_eq!(
            store
                .create_admin_account("Valid", Some("secret"), Some("x"))
                .unwrap(),
            0
        );
        let id = store
            .create_admin_account("Valid", Some("secret"), Some(" Admin "))
            .unwrap();
        assert!(id > 0);
        assert_eq!(
            store
                .create_admin_account("Valid", Some("secret"), None)
                .unwrap(),
            0
        );
        let heroes = store.list(id).unwrap();
        assert_eq!(heroes.len(), 1);
        assert_eq!(heroes[0].name, "Admin");
    }

    #[test]
    fn brood_clock_can_only_move_forward() {
        let (_directory, store) = store();
        assert_eq!(store.brood_ready().unwrap(), 0);
        assert!(store.claim_brood(1000, 5000).unwrap());
        assert_eq!(store.brood_ready().unwrap(), 5000);
        assert!(!store.claim_brood(2000, 6000).unwrap());
        assert!(store.claim_brood(5000, 6000).unwrap());
        assert_eq!(store.brood_ready().unwrap(), 6000);
    }

    #[test]
    fn action_log_and_gold_ledger_queries() {
        let (_directory, store) = store();
        let account = register(&store, "Logger");
        let hero = store.list(account).unwrap()[0].id;
        let connection = store.connect().unwrap();
        connection
            .execute(
                "INSERT INTO character_action_log(character_id,action,details,created_at) VALUES(?1,'craft','craft',10)",
                [hero],
            )
            .unwrap();
        connection
            .execute(
                "INSERT INTO gold_ledger(character_id,currency,delta,balance_after,reason,created_at) VALUES(?1,'gold',5,5,'quest',20)",
                [hero],
            )
            .unwrap();
        let actions = store
            .dashboard_log("character_action_log", hero, 100)
            .unwrap();
        assert_eq!(actions.len(), 1);
        assert_eq!(actions[0]["action"], "craft");
        let ledger = store.dashboard_log("gold_ledger", hero, 100).unwrap();
        assert_eq!(ledger.len(), 1);
        assert_eq!(ledger[0]["balance_after"], 5);
        assert!(store.dashboard_log("accounts", 0, 100).is_err());
    }

    #[test]
    fn valid_names_and_looks() {
        assert!(valid_name("abc"));
        assert!(valid_name("A_b9"));
        assert!(valid_name(&"a".repeat(24)));
        assert!(!valid_name(&"a".repeat(25)));
        assert!(!valid_name("ab"));
        assert!(!valid_name("has space"));
        assert!(!valid_name("héllo"));
        assert!(valid_look(0));
        assert!(!valid_look(3));
        assert!(!valid_look(-1));
    }
}
