//! PBKDF2-HMAC-SHA256 password hashes in the Java `pbkdf2:<iterations>:<salt>:<hash>`
//! format. Stored hashes stay valid across both servers.

use base64::Engine as _;
use base64::engine::general_purpose::STANDARD;
use pbkdf2::pbkdf2_hmac;
use sha2::Sha256;

const PREFIX: &str = "pbkdf2";
const ITERATIONS: u32 = 120_000;
const KEY_BYTES: usize = 32;
const SALT_BYTES: usize = 16;

/// Hash a password with a fresh random salt.
pub fn hash(password: &str) -> anyhow::Result<String> {
    let mut salt = [0u8; SALT_BYTES];
    getrandom::fill(&mut salt).map_err(|error| anyhow::anyhow!("no randomness: {error}"))?;
    Ok(hash_with_salt(password, &salt))
}

/// Hash with a caller-supplied salt. Tests use this to compare with Java.
pub fn hash_with_salt(password: &str, salt: &[u8]) -> String {
    let mut derived = [0u8; KEY_BYTES];
    pbkdf2_hmac::<Sha256>(password.as_bytes(), salt, ITERATIONS, &mut derived);
    format!(
        "{PREFIX}:{ITERATIONS}:{}:{}",
        STANDARD.encode(salt),
        STANDARD.encode(derived)
    )
}

/// True when the stored value uses the PBKDF2 format, even if it is malformed.
pub fn is_hash(stored: &str) -> bool {
    stored.starts_with("pbkdf2:")
}

/// Check a password against a stored hash. Malformed or unsupported values
/// return false instead of failing the login.
pub fn verify(password: &str, stored: &str) -> bool {
    if !is_hash(stored) {
        return false;
    }
    let parts: Vec<&str> = stored.split(':').collect();
    if parts.len() != 4 {
        return false;
    }
    let Ok(iterations) = parts[1].parse::<i32>() else {
        return false;
    };
    if iterations <= 0 {
        return false;
    }
    let Ok(salt) = STANDARD.decode(parts[2]) else {
        return false;
    };
    let Ok(expected) = STANDARD.decode(parts[3]) else {
        return false;
    };
    let mut actual = [0u8; KEY_BYTES];
    pbkdf2_hmac::<Sha256>(password.as_bytes(), &salt, iterations as u32, &mut actual);
    constant_time_equals(&expected, &actual)
}

pub fn constant_time_equals(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() {
        return false;
    }
    let mut difference = 0u8;
    for index in 0..a.len() {
        difference |= a[index] ^ b[index];
    }
    difference == 0
}

#[cfg(test)]
mod tests {
    use super::*;

    // Produced with Java's PasswordHasher algorithm and this fixed salt, so a
    // mismatch here means existing accounts would stop authenticating.
    const SALT: [u8; 16] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15];
    const JAVA_HASH_ASCII: &str =
        "pbkdf2:120000:AAECAwQFBgcICQoLDA0ODw==:LQx3A5lom6a6y+ehEBT1ovXVkl/KvukyTItJ5jnyxGw=";
    const JAVA_HASH_UNICODE: &str =
        "pbkdf2:120000:AAECAwQFBgcICQoLDA0ODw==:8uK+xUBUt5AxsCnL9nVE8zKsw04W2T6B3MBgNhV8sh4=";

    #[test]
    fn matches_java_hashes() {
        assert_eq!(hash_with_salt("correct horse", &SALT), JAVA_HASH_ASCII);
        assert_eq!(hash_with_salt("pässwörd", &SALT), JAVA_HASH_UNICODE);
        assert!(verify("correct horse", JAVA_HASH_ASCII));
        assert!(verify("pässwörd", JAVA_HASH_UNICODE));
        assert!(!verify("correct horse ", JAVA_HASH_ASCII));
        assert!(!verify("Correct horse", JAVA_HASH_ASCII));
    }

    #[test]
    fn hashes_round_trip_and_use_random_salt() {
        let first = hash("secret").unwrap();
        let second = hash("secret").unwrap();
        assert_ne!(first, second);
        assert!(is_hash(&first));
        assert!(verify("secret", &first));
        assert!(verify("secret", &second));
        assert!(!verify("other", &first));
    }

    #[test]
    fn rejects_malformed_hashes() {
        assert!(!verify("secret", "plaintext"));
        assert!(!verify("secret", "pbkdf2:120000:onlythree"));
        assert!(!verify("secret", "pbkdf2:0:AAECAwQFBgcICQoLDA0ODw==:AAAA"));
        assert!(!verify("secret", "pbkdf2:-5:AAECAwQFBgcICQoLDA0ODw==:AAAA"));
        assert!(!verify(
            "secret",
            "pbkdf2:abc:AAECAwQFBgcICQoLDA0ODw==:AAAA"
        ));
        assert!(!verify("secret", "pbkdf2:120000:not-base64:AAAA"));
        assert!(!verify("secret", "pbkdf2:120000:AAECAwQFBgcICQoLDA0ODw==:"));
    }
}
