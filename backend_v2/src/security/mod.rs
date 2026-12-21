//! Account credentials. The stored format matches the Java PasswordHasher so
//! either server can read the same accounts table.

pub mod password;

pub use password::{hash, is_hash, verify};
