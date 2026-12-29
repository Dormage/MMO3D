//! Renaming a character and its account from the dashboard.

use std::collections::{HashMap, HashSet};

use rusqlite::{Connection, OptionalExtension, Transaction, params};
use serde_json::Value;

use crate::storage::Store;
use crate::storage::store::{BOT, valid_name};

/// What a rename changed, for the running game.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Renamed {
    pub account: i64,
    pub name: String,
    pub username: String,
    /// IDs of the items this character crafted. They now carry the new name.
    pub crafted: HashSet<String>,
}

const RULE: &str = "Names have 3 to 24 letters, digits or underscores.";

impl Store {
    /// Give a character and its account new names. `username` signs in and is
    /// shown in chat, `name` is shown on crafted items. A bot has one name for
    /// both. The inner error says why the names are refused.
    pub fn rename(
        &self,
        character: i64,
        name: &str,
        username: &str,
    ) -> anyhow::Result<Result<Renamed, String>> {
        let refuse = |text: &str| Ok(Err(text.to_string()));
        let mut connection = self.connect()?;
        let transaction = connection.transaction()?;
        let known: Option<(i64, String, String, String)> = transaction
            .query_row(
                "SELECT a.id,a.username,a.role,c.name FROM characters c
                 JOIN accounts a ON a.id=c.account_id WHERE c.id=?1",
                [character],
                |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
            )
            .optional()?;
        let Some((account, before, role, old_name)) = known else {
            return refuse("Character not found.");
        };
        let username = if role == BOT { name } else { username };
        if name == old_name && username == before {
            return refuse("Type a new name first.");
        }
        if (name != old_name && !valid_name(name)) || (username != before && !valid_name(username))
        {
            return refuse(RULE);
        }
        if name != old_name
            && exists(
                &transaction,
                "SELECT EXISTS(SELECT 1 FROM characters WHERE name=?1 COLLATE NOCASE AND id<>?2)",
                name,
                character,
            )?
        {
            return refuse("Another character already has this name.");
        }
        if username != before
            && (exists(
                &transaction,
                "SELECT EXISTS(SELECT 1 FROM accounts WHERE username=?1 AND id<>?2)",
                username,
                account,
            )? || (!username.eq_ignore_ascii_case(&before)
                && exists(
                    &transaction,
                    "SELECT EXISTS(SELECT 1 FROM bots WHERE name=?1 AND ?2=?2)",
                    username,
                    0,
                )?))
        {
            return refuse("Another account already has this name.");
        }
        transaction.execute(
            "UPDATE characters SET name=?1 WHERE id=?2",
            params![name, character],
        )?;
        if username != before {
            transaction.execute(
                "UPDATE accounts SET username=?1 WHERE id=?2",
                params![username, account],
            )?;
            if role == BOT {
                transaction.execute(
                    "UPDATE bots SET name=?1 WHERE name=?2",
                    params![username, before],
                )?;
            }
        }
        let mut crafted = HashSet::new();
        if name != old_name {
            crafted = transaction
                .prepare("SELECT id FROM item_instances WHERE creator_character_id=?1")?
                .query_map([character], |row| row.get(0))?
                .collect::<rusqlite::Result<_>>()?;
            sign_items(&transaction)?;
        }
        transaction.execute(
            "INSERT INTO character_action_log(character_id,action,details,created_at)
             VALUES(?1,'admin_rename',?2,?3)",
            params![
                character,
                format!("{old_name} @{before} to {name} @{username}"),
                crate::clock::now_ms()
            ],
        )?;
        transaction.commit()?;
        Ok(Ok(Renamed {
            account,
            name: name.to_string(),
            username: username.to_string(),
            crafted,
        }))
    }
}

fn exists(connection: &Connection, query: &str, name: &str, id: i64) -> anyhow::Result<bool> {
    Ok(connection.query_row(query, params![name, id], |row| row.get(0))?)
}

/// Crafted items name their maker, both in their own table and in every bag,
/// guild bank and letter that holds one. The two must agree or the bag can no
/// longer be saved. Put the present character name in all of them.
fn sign_items(transaction: &Transaction) -> anyhow::Result<usize> {
    let makers: HashMap<String, String> = transaction
        .prepare(
            "SELECT i.id,c.name FROM item_instances i
             JOIN characters c ON c.id=i.creator_character_id WHERE i.crafted_by<>c.name",
        )?
        .query_map([], |row| Ok((row.get(0)?, row.get(1)?)))?
        .collect::<rusqlite::Result<_>>()?;
    if makers.is_empty() {
        return Ok(0);
    }
    for (id, name) in &makers {
        transaction.execute(
            "UPDATE item_instances SET crafted_by=?1 WHERE id=?2",
            params![name, id],
        )?;
    }
    for (table, row_id, column) in [
        ("character_inventory", "character_id", "snapshot"),
        ("guild_items", "rowid", "item"),
        ("mail", "rowid", "item"),
    ] {
        let rows: Vec<(i64, String)> = transaction
            .prepare(&format!(
                "SELECT {row_id},{column} FROM {table} WHERE instr({column},'\"instanceId\"')>0"
            ))?
            .query_map([], |row| Ok((row.get(0)?, row.get(1)?)))?
            .collect::<rusqlite::Result<_>>()?;
        for (id, text) in rows {
            // Unreadable rows stay untouched, as in the other migrations.
            let Ok(mut value) = serde_json::from_str::<Value>(&text) else {
                continue;
            };
            if sign(&mut value, &makers) {
                transaction.execute(
                    &format!("UPDATE {table} SET {column}=?1 WHERE {row_id}=?2"),
                    params![serde_json::to_string(&value)?, id],
                )?;
            }
        }
    }
    Ok(makers.len())
}

/// Returns whether anything changed.
fn sign(value: &mut Value, makers: &HashMap<String, String>) -> bool {
    match value {
        Value::Object(fields) => {
            let maker = fields
                .get("instanceId")
                .and_then(Value::as_str)
                .and_then(|id| makers.get(id));
            if let Some(maker) = maker {
                fields.insert("craftedBy".to_string(), Value::from(maker.as_str()));
                return true;
            }
            fields
                .values_mut()
                .fold(false, |changed, value| sign(value, makers) || changed)
        }
        Value::Array(rows) => rows
            .iter_mut()
            .fold(false, |changed, value| sign(value, makers) || changed),
        _ => false,
    }
}

/// Items made before 30 December 2026 carry the account name of their maker,
/// which is what the player signs in with. Runs once.
pub(crate) fn sign_old_items(connection: &mut Connection) -> anyhow::Result<()> {
    let transaction = connection.transaction()?;
    let first = transaction.execute(
        "INSERT OR IGNORE INTO schema_migration(name) VALUES('character_makers')",
        [],
    )?;
    if first > 0 {
        let count = sign_items(&transaction)?;
        if count > 0 {
            println!("[inventory] {count} crafted items now name the character");
        }
    }
    transaction.commit()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn store() -> (tempfile::TempDir, Store) {
        let directory = tempfile::tempdir().unwrap();
        let store = Store::open(directory.path().join("test.sqlite")).unwrap();
        (directory, store)
    }

    fn character(store: &Store, account: i64) -> i64 {
        store.list(account).unwrap()[0].id
    }

    #[test]
    fn renames_the_account_and_what_it_crafted() {
        let (_directory, store) = store();
        let rude = store
            .create_admin_account("Rude", Some("secret"), Some("Ruder"))
            .unwrap();
        let other = store
            .create_admin_account("Other", Some("secret"), None)
            .unwrap();
        let (id, holder) = (character(&store, rude), character(&store, other));
        let bag = r#"{"rev":0,"slots":{"0":{"uid":1,"key":"cape","instanceId":"a","craftedBy":"Rude"},"1":{"uid":2,"key":"cape","instanceId":"b","craftedBy":"Other"}}}"#;
        store.inventory(holder, bag).unwrap();
        for (item, maker, name) in [("a", id, "Rude"), ("b", holder, "Other")] {
            store
                .connect()
                .unwrap()
                .execute(
                    "INSERT INTO item_instances VALUES(?1,'cape',1,?2,?3,?4,0)",
                    params![item, maker, name, holder],
                )
                .unwrap();
        }
        // Old items get the character name once, when the server starts.
        let connection = store.connect().unwrap();
        connection
            .execute(
                "DELETE FROM schema_migration WHERE name='character_makers'",
                [],
            )
            .unwrap();
        drop(connection);
        for _ in 0..2 {
            sign_old_items(&mut store.connect().unwrap()).unwrap();
            let saved = store.inventory(holder, "{}").unwrap();
            assert!(saved.contains(r#""craftedBy":"Ruder""#) && !saved.contains(r#""Rude""#));
        }

        assert!(store.rename(id, "Other", "Rude").unwrap().is_err());
        assert!(store.rename(id, "Kind", "other").unwrap().is_err());
        assert!(store.rename(id, "no spaces", "Rude").unwrap().is_err());
        assert!(store.rename(id, "Ruder", "Rude").unwrap().is_err());
        assert!(store.rename(999, "Kind", "Kind").unwrap().is_err());

        let renamed = store.rename(id, "Kind", "Kinder").unwrap().unwrap();
        assert_eq!(renamed.crafted, HashSet::from(["a".to_string()]));
        assert!(store.authenticate("Rude", "secret", false, false).unwrap() <= 0);
        assert_eq!(
            store
                .authenticate("Kinder", "secret", false, false)
                .unwrap(),
            rude
        );
        let saved = store.inventory(holder, "{}").unwrap();
        assert!(saved.contains(r#""craftedBy":"Kind""#) && saved.contains("Other"));
        assert!(!saved.contains("Rude"));
        let maker: String = store
            .connect()
            .unwrap()
            .query_row(
                "SELECT crafted_by FROM item_instances WHERE id='a'",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(maker, "Kind");
    }

    #[test]
    fn a_bot_keeps_one_name_and_its_group() {
        let (_directory, store) = store();
        let group = crate::storage::bots::NewGroup {
            kind: "wood",
            region: "town",
            home: "town",
            size: 1,
            gold: 40,
        };
        store.create_bot_group(&group).unwrap().unwrap();
        let old = store.bot_groups().unwrap()[0].names[0].clone();
        let account = store.bot_account(&old, 0, "{}").unwrap();
        let id = character(&store, account);
        store.rename(id, "Woody", "ignored").unwrap().unwrap();
        assert_eq!(store.bot_groups().unwrap()[0].names, ["Woody"]);
        assert_eq!(store.bot_account("Woody", 0, "{}").unwrap(), account);
    }
}
