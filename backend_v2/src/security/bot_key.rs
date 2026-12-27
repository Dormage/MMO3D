//! The shared secret admin-run bots sign in with, kept in a file that both the
//! server and the bot container can read.

use std::io::Write;
use std::path::Path;

use anyhow::{Context, bail};

const MIN_LENGTH: usize = 32;

/// Read the key, or create the file with a new random key.
pub fn load(file: &Path) -> anyhow::Result<String> {
    if !file.exists() {
        let mut bytes = [0u8; 32];
        getrandom::fill(&mut bytes).map_err(|error| anyhow::anyhow!("no randomness: {error}"))?;
        let mut options = std::fs::OpenOptions::new();
        options.write(true).create_new(true);
        #[cfg(unix)]
        std::os::unix::fs::OpenOptionsExt::mode(&mut options, 0o600);
        options
            .open(file)
            .and_then(|mut out| writeln!(out, "{}", hex::encode(bytes)))
            .with_context(|| format!("creating {}", file.display()))?;
    }
    let text =
        std::fs::read_to_string(file).with_context(|| format!("reading {}", file.display()))?;
    let key = text.trim();
    if key.len() < MIN_LENGTH {
        bail!("the bot key needs at least {MIN_LENGTH} characters");
    }
    Ok(key.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn creates_a_private_key_once_and_refuses_short_ones() {
        let directory = tempfile::tempdir().unwrap();
        let file = directory.path().join("bot.key");
        let key = load(&file).unwrap();
        assert_eq!(key.len(), 64);
        assert_eq!(load(&file).unwrap(), key);
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = std::fs::metadata(&file).unwrap().permissions().mode();
            assert_eq!(mode & 0o777, 0o600);
        }
        std::fs::write(&file, "short\n").unwrap();
        assert!(load(&file).is_err());
    }
}
