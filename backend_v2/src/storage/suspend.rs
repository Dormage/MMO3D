//! Keeping a character or a whole account out of the game from the dashboard.

use rusqlite::{OptionalExtension, params};

use crate::storage::Store;
use crate::storage::store::BOT;

pub const ACCOUNT_SUSPENDED: &str = "This account is suspended.";
pub const CHARACTER_SUSPENDED: &str = "This character is suspended.";

/// Whose suspension changed, for the running game.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Suspended {
    pub account: i64,
    pub name: String,
    pub username: String,
}

impl Store {
    /// Suspend a character, or its whole account, or lift that again. The two
    /// are separate. The inner error says why the change is refused.
    pub fn suspend(
        &self,
        character: i64,
        whole_account: bool,
        suspended: bool,
    ) -> anyhow::Result<Result<Suspended, String>> {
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
        let Some((account, username, role, name)) = known else {
            return refuse("Character not found.");
        };
        if role == BOT {
            return refuse("Stop bots on the Bots page.");
        }
        let changed = if whole_account {
            transaction.execute(
                "UPDATE accounts SET suspended=?1 WHERE id=?2 AND suspended<>?1",
                params![suspended, account],
            )?
        } else {
            transaction.execute(
                "UPDATE characters SET suspended=?1 WHERE id=?2 AND suspended<>?1",
                params![suspended, character],
            )?
        };
        if changed == 0 {
            return refuse(if suspended {
                "Already suspended."
            } else {
                "Not suspended."
            });
        }
        transaction.execute(
            "INSERT INTO character_action_log(character_id,action,details,created_at)
             VALUES(?1,?2,?3,?4)",
            params![
                character,
                if suspended {
                    "admin_suspend"
                } else {
                    "admin_unsuspend"
                },
                if whole_account {
                    format!("account @{username}")
                } else {
                    format!("character {name}")
                },
                crate::clock::now_ms()
            ],
        )?;
        transaction.commit()?;
        Ok(Ok(Suspended {
            account,
            name,
            username,
        }))
    }

    pub fn account_suspended(&self, account: i64) -> anyhow::Result<bool> {
        Ok(self
            .connect()?
            .query_row(
                "SELECT suspended FROM accounts WHERE id=?1",
                [account],
                |row| row.get(0),
            )
            .optional()?
            .unwrap_or(false))
    }

    /// Why a character may not enter the world, if it may not.
    pub fn entry_refusal(&self, character: i64) -> anyhow::Result<Option<&'static str>> {
        let state: Option<(bool, bool)> = self
            .connect()?
            .query_row(
                "SELECT a.suspended,c.suspended FROM characters c
                 JOIN accounts a ON a.id=c.account_id WHERE c.id=?1",
                [character],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .optional()?;
        Ok(match state {
            Some((true, _)) => Some(ACCOUNT_SUSPENDED),
            Some((_, true)) => Some(CHARACTER_SUSPENDED),
            _ => None,
        })
    }
}
