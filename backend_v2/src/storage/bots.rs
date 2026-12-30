//! Groups of admin-run bots: what they do, where, and which characters belong
//! to them.

use std::collections::HashSet;

use anyhow::Result;
use rand::Rng;
use rand::seq::IndexedRandom;
use rusqlite::{Connection, OptionalExtension, params};

use crate::storage::Store;

/// The server takes 512 connections. The rest stays free for players.
pub const TOTAL: i64 = 400;
const PER_MAP: i64 = 4;
const STARTING_GOLD: i64 = 100;
pub const MAX_GOLD: i64 = 10_000;

const FIRST: [&str; 40] = [
    "Al", "Ber", "Bran", "Cor", "Cael", "Dag", "Dor", "Eld", "Ev", "Fen", "Finn", "Gar", "Gwen",
    "Hal", "Har", "Isa", "Jor", "Kel", "Kor", "Lor", "Lys", "Mar", "Mir", "Nor", "Nia", "Ol",
    "Per", "Quin", "Ral", "Ros", "Sel", "Sor", "Tal", "Tor", "Ul", "Val", "Ver", "Wil", "Yor",
    "Zan",
];
const LAST: [&str; 24] = [
    "a", "an", "ard", "den", "dric", "en", "eth", "ia", "ik", "in", "ion", "is", "la", "len",
    "mir", "na", "or", "ra", "ric", "th", "us", "vin", "wyn", "yn",
];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BotGroup {
    pub id: i64,
    pub kind: String,
    pub region: String,
    pub home: String,
    pub gold: i64,
    pub running: bool,
    pub names: Vec<String>,
}

pub struct NewGroup<'a> {
    pub kind: &'a str,
    pub region: &'a str,
    pub home: &'a str,
    pub size: i64,
    pub gold: i64,
}

fn per_map(connection: &Connection) -> Result<i64> {
    Ok(connection
        .query_row("SELECT per_map FROM bot_limit", [], |row| row.get(0))
        .optional()?
        .unwrap_or(PER_MAP))
}

/// A name a player could have picked, unused by anyone.
fn fresh_name(connection: &Connection, random: &mut impl Rng) -> Result<String> {
    loop {
        let first = FIRST.choose(random).expect("names are listed");
        let last = LAST.choose(random).expect("names are listed");
        let mut name = format!("{first}{last}");
        match random.random_range(0..10) {
            0..3 => name.push_str(&random.random_range(1..100).to_string()),
            3 => name = name.to_lowercase(),
            4 => name.push_str(&format!("_{}", random.random_range(1..10))),
            _ => {}
        }
        let taken: bool = connection.query_row(
            "SELECT EXISTS(SELECT 1 FROM accounts WHERE username=?1)
                 OR EXISTS(SELECT 1 FROM characters WHERE name=?1)
                 OR EXISTS(SELECT 1 FROM bots WHERE name=?1)",
            [&name],
            |row| row.get(0),
        )?;
        if !taken && crate::storage::store::valid_name(&name) {
            return Ok(name);
        }
    }
}

impl Store {
    /// Accounts that sign in with the bot key.
    pub fn bot_accounts(&self) -> Result<HashSet<i64>> {
        let connection = self.connect()?;
        let mut statement = connection.prepare("SELECT id FROM accounts WHERE role=?1")?;
        let ids = statement.query_map([crate::storage::store::BOT], |row| row.get(0))?;
        Ok(ids.collect::<rusqlite::Result<_>>()?)
    }

    pub fn bot_groups(&self) -> Result<Vec<BotGroup>> {
        let connection = self.connect()?;
        let mut statement = connection
            .prepare("SELECT id,kind,region,home,gold,running FROM bot_groups ORDER BY id")?;
        let mut groups = statement
            .query_map([], |row| {
                Ok(BotGroup {
                    id: row.get(0)?,
                    kind: row.get(1)?,
                    region: row.get(2)?,
                    home: row.get(3)?,
                    gold: row.get(4)?,
                    running: row.get(5)?,
                    names: Vec::new(),
                })
            })?
            .collect::<rusqlite::Result<Vec<_>>>()?;
        let mut members =
            connection.prepare("SELECT name FROM bots WHERE group_id=? ORDER BY name")?;
        for group in &mut groups {
            group.names = members
                .query_map([group.id], |row| row.get(0))?
                .collect::<rusqlite::Result<_>>()?;
        }
        Ok(groups)
    }

    pub fn bot_limit(&self) -> Result<i64> {
        per_map(&*self.connect()?)
    }

    pub fn set_bot_limit(&self, limit: i64) -> Result<()> {
        self.connect()?.execute(
            "INSERT INTO bot_limit(id,per_map) VALUES(1,?1)
             ON CONFLICT(id) DO UPDATE SET per_map=excluded.per_map",
            [limit],
        )?;
        Ok(())
    }

    /// Create a running group. Free bots of the same type are used first. The
    /// inner error says which limit is in the way.
    pub fn create_bot_group(&self, group: &NewGroup) -> Result<Result<i64, String>> {
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        let limit = per_map(&transaction)?;
        let (here, total): (i64, i64) = transaction.query_row(
            "SELECT count(*) FILTER (WHERE g.kind=?1 AND g.region=?2), count(*)
             FROM bots b JOIN bot_groups g ON g.id=b.group_id",
            params![group.kind, group.region],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )?;
        if here + group.size > limit {
            return Ok(Err(format!(
                "This map already has {here} bots of this type. The limit is {limit}."
            )));
        }
        if total + group.size > TOTAL {
            return Ok(Err(format!(
                "There are {total} bots already. The limit is {TOTAL}."
            )));
        }
        let id: i64 = transaction.query_row(
            "INSERT INTO bot_groups(kind,region,home,gold,running) VALUES(?1,?2,?3,?4,1)
             RETURNING id",
            params![group.kind, group.region, group.home, group.gold],
            |row| row.get(0),
        )?;
        let reused = transaction.execute(
            "UPDATE bots SET group_id=?1 WHERE name IN
             (SELECT name FROM bots WHERE group_id IS NULL AND kind=?3
              ORDER BY random() LIMIT ?2)",
            params![id, group.size, group.kind],
        )? as i64;
        let mut random = rand::rng();
        for _ in reused..group.size {
            let name = fresh_name(&transaction, &mut random)?;
            transaction.execute(
                "INSERT INTO bots(name,group_id,kind) VALUES(?1,?2,?3)",
                params![name, id, group.kind],
            )?;
        }
        transaction.commit()?;
        Ok(Ok(id))
    }

    /// Start or stop one group, or all of them. Returns how many exist.
    pub fn run_bots(&self, group: Option<i64>, running: bool) -> Result<usize> {
        Ok(self.connect()?.execute(
            "UPDATE bot_groups SET running=?1 WHERE ?2 IS NULL OR id=?2",
            params![running, group],
        )?)
    }

    /// Remove a group. Its characters keep their gold and wait for a new one.
    pub fn remove_bot_group(&self, group: i64) -> Result<bool> {
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        transaction.execute("UPDATE bots SET group_id=NULL WHERE group_id=?", [group])?;
        let removed = transaction.execute("DELETE FROM bot_groups WHERE id=?", [group])?;
        transaction.commit()?;
        Ok(removed > 0)
    }

    /// Gold a new bot character starts with, and what it does.
    pub fn bot_start(&self, name: &str) -> Result<(i64, String)> {
        Ok(self
            .connect()?
            .query_row(
                "SELECT g.gold,g.kind FROM bots b JOIN bot_groups g ON g.id=b.group_id WHERE b.name=?",
                [name],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .optional()?
            .unwrap_or_else(|| (STARTING_GOLD, String::new())))
    }

    /// The town a bot lives in. Only the two cities can be a home.
    pub fn bot_home(&self, name: &str) -> Result<String> {
        Ok(self
            .connect()?
            .query_row(
                "SELECT g.home FROM bots b JOIN bot_groups g ON g.id=b.group_id
                 WHERE b.name=? AND g.home IN ('town','desert')",
                [name],
                |row| row.get(0),
            )
            .optional()?
            .unwrap_or_else(|| "town".to_string()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn group(region: &str, size: i64) -> NewGroup<'_> {
        NewGroup {
            kind: "wood",
            region,
            home: "town",
            size,
            gold: 40,
        }
    }

    #[test]
    fn groups_respect_the_limits_and_reuse_free_bots() {
        let directory = tempfile::tempdir().unwrap();
        let store = Store::open(directory.path().join("test.sqlite")).unwrap();
        let first = store.create_bot_group(&group("town", 3)).unwrap().unwrap();
        assert!(store.create_bot_group(&group("town", 2)).unwrap().is_err());
        store
            .create_bot_group(&group("island", 4))
            .unwrap()
            .unwrap();
        store.set_bot_limit(TOTAL).unwrap();
        let crowd = group("town", TOTAL - 6);
        assert!(store.create_bot_group(&crowd).unwrap().is_err());

        let groups = store.bot_groups().unwrap();
        assert_eq!((groups[0].names.len(), groups[1].names.len()), (3, 4));
        assert!(groups.iter().all(|group| group.running));
        assert_eq!(
            store.bot_start(&groups[0].names[0]).unwrap(),
            (40, "wood".to_string())
        );
        assert_eq!(store.bot_start("Stranger").unwrap().0, STARTING_GOLD);

        assert_eq!(store.run_bots(Some(first), false).unwrap(), 1);
        assert_eq!(store.run_bots(None, false).unwrap(), 2);
        assert!(
            store
                .bot_groups()
                .unwrap()
                .iter()
                .all(|group| !group.running)
        );

        let old = groups[0].names.clone();
        let homes = |name: &str| -> (String, String) {
            let account = store.bot_account(name, 0, "{}").unwrap();
            let connection = store.connect().unwrap();
            let row = "SELECT region,home_city FROM characters WHERE account_id=?";
            connection
                .query_row(row, [account], |row| Ok((row.get(0)?, row.get(1)?)))
                .unwrap()
        };
        let both = |city: &str| (city.to_string(), city.to_string());
        assert_eq!(homes(&old[0]), both("town"));
        let desert = NewGroup {
            kind: "craft",
            home: "desert",
            ..group("desert", 1)
        };
        let desert = store.create_bot_group(&desert).unwrap().unwrap();
        let crafter = store.bot_groups().unwrap()[2].names[0].clone();
        assert_eq!(homes(&crafter), both("desert"));
        assert!(store.remove_bot_group(desert).unwrap());
        // Without a group it lives in the first town, but stays where it is.
        assert_eq!(homes(&crafter), ("desert".to_string(), "town".to_string()));
        assert!(store.remove_bot_group(first).unwrap());
        assert!(!store.remove_bot_group(first).unwrap());
        // Another trade gets its own characters.
        let miners = NewGroup {
            kind: "ore",
            ..group("town", 2)
        };
        store.create_bot_group(&miners).unwrap().unwrap();
        let miners = store.bot_groups().unwrap()[1].names.clone();
        assert!(old.iter().all(|name| !miners.contains(name)));
        store.create_bot_group(&group("town", 4)).unwrap().unwrap();
        let names = store.bot_groups().unwrap()[2].names.clone();
        assert_eq!(names.len(), 4);
        assert!(old.iter().all(|name| names.contains(name)));
    }
}
