//! Renaming a character and its account from the dashboard.

use anyhow::Context;
use rusqlite::{Connection, OptionalExtension, params};
use serde_json::Value;

use crate::storage::Store;
use crate::storage::store::{BOT, valid_name};

/// What a rename changed, for the running game.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Renamed {
    pub account: i64,
    pub name: String,
    pub username: String,
    /// The account name before, which crafted items carried.
    pub before: String,
}

const RULE: &str = "Names have 3 to 24 letters, digits or underscores.";

impl Store {
    /// Give a character and its account new names. `username` signs in and is
    /// shown in chat and on crafted items. A bot has one name for both. The
    /// inner error says why the names are refused.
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
            rename_maker(&transaction, account, &before, username)?;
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
            before,
        }))
    }
}

fn exists(connection: &Connection, query: &str, name: &str, id: i64) -> anyhow::Result<bool> {
    Ok(connection.query_row(query, params![name, id], |row| row.get(0))?)
}

/// Crafted items name their maker, both in their own table and in every bag
/// that holds one. The two must agree or the bag can no longer be saved.
fn rename_maker(
    connection: &Connection,
    account: i64,
    before: &str,
    after: &str,
) -> anyhow::Result<()> {
    connection.execute(
        "UPDATE item_instances SET crafted_by=?1 WHERE crafted_by=?2 AND creator_character_id IN
         (SELECT id FROM characters WHERE account_id=?3)",
        params![after, before, account],
    )?;
    let rows: Vec<(i64, String)> = connection
        .prepare(
            "SELECT character_id,snapshot FROM character_inventory
             WHERE instr(snapshot,'\"craftedBy\":\"'||?1||'\"')>0",
        )?
        .query_map([before], |row| Ok((row.get(0)?, row.get(1)?)))?
        .collect::<rusqlite::Result<_>>()?;
    for (id, text) in rows {
        let mut bag: Value = serde_json::from_str(&text)
            .with_context(|| format!("reading inventory JSON for character {id}"))?;
        replace(&mut bag, before, after);
        connection.execute(
            "UPDATE character_inventory SET snapshot=?1 WHERE character_id=?2",
            params![serde_json::to_string(&bag)?, id],
        )?;
    }
    for table in ["guild_items", "mail"] {
        connection.execute(
            &format!(
                "UPDATE {table} SET item=json_set(item,'$.craftedBy',?1)
                 WHERE item->>'craftedBy'=?2"
            ),
            params![after, before],
        )?;
    }
    Ok(())
}

fn replace(value: &mut Value, before: &str, after: &str) {
    match value {
        Value::Object(fields) => {
            for (key, value) in fields {
                if key == "craftedBy" && value == before {
                    *value = Value::String(after.to_string());
                } else {
                    replace(value, before, after);
                }
            }
        }
        Value::Array(rows) => rows
            .iter_mut()
            .for_each(|value| replace(value, before, after)),
        _ => {}
    }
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
        let bag = r#"{"rev":0,"slots":{"0":{"uid":1,"key":"cape","craftedBy":"Rude"},"1":{"uid":2,"key":"cape","craftedBy":"Other"}}}"#;
        store.inventory(holder, bag).unwrap();
        store
            .connect()
            .unwrap()
            .execute(
                "INSERT INTO item_instances VALUES('a','cape',1,?1,'Rude',?2,0)",
                params![id, holder],
            )
            .unwrap();

        assert!(store.rename(id, "Other", "Rude").unwrap().is_err());
        assert!(store.rename(id, "Kind", "other").unwrap().is_err());
        assert!(store.rename(id, "no spaces", "Rude").unwrap().is_err());
        assert!(store.rename(id, "Ruder", "Rude").unwrap().is_err());
        assert!(store.rename(999, "Kind", "Kind").unwrap().is_err());

        let renamed = store.rename(id, "Kind", "Kinder").unwrap().unwrap();
        assert_eq!(renamed.before, "Rude");
        assert!(store.authenticate("Rude", "secret", false, false).unwrap() <= 0);
        assert_eq!(
            store
                .authenticate("Kinder", "secret", false, false)
                .unwrap(),
            rude
        );
        let saved = store.inventory(holder, "{}").unwrap();
        assert!(saved.contains(r#""craftedBy":"Kinder""#) && saved.contains("Other"));
        assert!(!saved.contains("Rude"));
        let maker: String = store
            .connect()
            .unwrap()
            .query_row("SELECT crafted_by FROM item_instances", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(maker, "Kinder");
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
