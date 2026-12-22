//! Errors shared by the world editor file commands.
//!
//! Validation messages reach the dashboard as HTTP 400. Filesystem failures
//! keep their source for the server log and become HTTP 500.

#[derive(Debug)]
pub enum WorldEditError {
    Invalid(String),
    Io(std::io::Error),
}

impl WorldEditError {
    pub fn invalid(message: impl Into<String>) -> Self {
        Self::Invalid(message.into())
    }
}

impl From<std::io::Error> for WorldEditError {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error)
    }
}
