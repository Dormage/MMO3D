//! Process configuration and filesystem layout.
//!
//! The Rust server takes a repository root and derives every path from it.
//! Server-owned content lives under `backend_v2/`.

use std::net::{Ipv4Addr, SocketAddr};
use std::path::{Path, PathBuf};

use anyhow::{Context, bail};

#[derive(Debug, Clone)]
pub struct Config {
    /// Repository root that contains `data/` and `backend_v2/`.
    pub root: PathBuf,
    pub data_dir: PathBuf,
    pub content_dir: PathBuf,
    pub maps_dir: PathBuf,
    pub world_edits_dir: PathBuf,
    pub build_dir: PathBuf,
    pub admin_dir: PathBuf,
    pub audio_dir: PathBuf,
    pub voice_source_dir: PathBuf,
    pub quests_file: PathBuf,
    pub db_path: PathBuf,
    pub listen: SocketAddr,
    pub dashboard_port: u16,
    /// File with the key admin-run bots sign in with. Without it bots are off.
    pub bot_key_file: Option<PathBuf>,
}

impl Config {
    pub fn from_args(args: impl IntoIterator<Item = String>) -> anyhow::Result<Self> {
        let args: Vec<String> = args.into_iter().collect();
        let mut root: Option<PathBuf> = std::env::var_os("MMO_ROOT").map(PathBuf::from);
        let mut db: Option<PathBuf> = None;
        let mut quests: Option<PathBuf> = None;
        let mut port: Option<u16> = None;
        let mut bind: Option<Ipv4Addr> = None;
        let mut dashboard_port: u16 = 9090;
        let mut bot_key_file: Option<PathBuf> = None;
        let mut index = 0;
        while index < args.len() {
            match args[index].as_str() {
                "--root" => {
                    index += 1;
                    root = Some(PathBuf::from(
                        args.get(index).context("--root needs a directory")?,
                    ));
                }
                "--db" => {
                    index += 1;
                    db = Some(PathBuf::from(args.get(index).context("--db needs a path")?));
                }
                "--quests" => {
                    index += 1;
                    quests = Some(PathBuf::from(
                        args.get(index).context("--quests needs a path")?,
                    ));
                }
                "--bind" => {
                    index += 1;
                    let value = args.get(index).context("--bind needs an IPv4 address")?;
                    let address: Ipv4Addr = value
                        .parse()
                        .with_context(|| format!("invalid bind address: {value}"))?;
                    bind = Some(address);
                }
                "--dashboard-port" => {
                    index += 1;
                    let value = args
                        .get(index)
                        .context("--dashboard-port needs a port number")?;
                    dashboard_port = value
                        .parse()
                        .with_context(|| format!("invalid dashboard port: {value}"))?;
                }
                "--bot-key-file" => {
                    index += 1;
                    bot_key_file = Some(PathBuf::from(
                        args.get(index).context("--bot-key-file needs a path")?,
                    ));
                }
                // run.sh passes --online before the Java entry point. The Rust
                // binary is always the online server, so accept and ignore it.
                "--online" => {}
                option if option.starts_with("--") => bail!("unknown option: {option}"),
                value => {
                    if port.is_some() {
                        bail!("unexpected argument: {value}");
                    }
                    port = Some(
                        value
                            .parse()
                            .with_context(|| format!("invalid port: {value}"))?,
                    );
                }
            }
            index += 1;
        }

        let root = root.unwrap_or_else(default_root);
        if !root.is_dir() {
            bail!("MMO root is not a directory: {}", root.display());
        }
        if dashboard_port == 0 {
            bail!("dashboard port must be between 1 and 65535");
        }
        let bind = bind.unwrap_or(Ipv4Addr::LOCALHOST);
        if !bind.is_loopback() && !bind.is_private() {
            bail!("Bind to a private LAN or loopback IPv4 address");
        }

        let data_dir = root.join("data");
        let backend_dir = root.join("backend_v2");
        let content_dir = backend_dir.join("data");
        let db_path = db.unwrap_or_else(|| content_dir.join("mmo3d.sqlite"));
        let quests_file = quests.unwrap_or_else(|| data_dir.join("quests.json"));

        Ok(Self {
            maps_dir: backend_dir.join("maps"),
            world_edits_dir: backend_dir.join("world-edits"),
            build_dir: backend_dir.join("build"),
            admin_dir: backend_dir.join("admin"),
            audio_dir: root.join("assets").join("audio"),
            voice_source_dir: root.join("voice_source"),
            listen: SocketAddr::from((bind, port.unwrap_or(8088))),
            db_path,
            quests_file,
            data_dir,
            content_dir,
            root,
            dashboard_port,
            bot_key_file,
        })
    }

    /// A file from `backend_v2/data`, the server-owned content directory.
    pub fn content_file(&self, name: &str) -> PathBuf {
        self.content_dir.join(name)
    }

    pub fn exists(&self) -> bool {
        self.data_dir.is_dir() && Path::new(&self.content_dir).is_dir()
    }
}

/// Default repository root. Accepts the repo root and the `server/` or
/// `backend_v2/` working directories.
fn default_root() -> PathBuf {
    let cwd = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    let has_repo_layout = |dir: &Path| dir.join("data").is_dir() && dir.join("backend_v2").is_dir();
    if has_repo_layout(&cwd) {
        return cwd;
    }
    if cwd
        .file_name()
        .is_some_and(|name| name == "server" || name == "backend_v2")
        && let Some(parent) = cwd.parent()
        && has_repo_layout(parent)
    {
        return parent.to_path_buf();
    }
    cwd
}

#[cfg(test)]
mod tests {
    use super::*;

    fn root() -> tempfile::TempDir {
        tempfile::tempdir().unwrap()
    }

    #[test]
    fn derives_paths_from_the_repository_root() {
        let root = root();
        std::fs::create_dir_all(root.path().join("data")).unwrap();
        std::fs::create_dir_all(root.path().join("backend_v2")).unwrap();
        let config =
            Config::from_args(["--root".to_string(), root.path().display().to_string()]).unwrap();
        assert_eq!(config.data_dir, root.path().join("data"));
        assert_eq!(
            config.content_dir,
            root.path().join("backend_v2").join("data")
        );
        assert_eq!(config.maps_dir, root.path().join("backend_v2").join("maps"));
        assert_eq!(
            config.world_edits_dir,
            root.path().join("backend_v2").join("world-edits")
        );
        assert_eq!(
            config.db_path,
            root.path()
                .join("backend_v2")
                .join("data")
                .join("mmo3d.sqlite")
        );
        assert_eq!(
            config.quests_file,
            root.path().join("data").join("quests.json")
        );
        assert_eq!(
            config.admin_dir,
            root.path().join("backend_v2").join("admin")
        );
        assert_eq!(config.listen, SocketAddr::from(([127, 0, 0, 1], 8088)));
        assert_eq!(config.dashboard_port, 9090);
    }

    #[test]
    fn parses_overrides() {
        let root = root();
        let config = Config::from_args([
            "8089".to_string(),
            "--bind".to_string(),
            "127.0.0.1".to_string(),
            "--root".to_string(),
            root.path().display().to_string(),
            "--db".to_string(),
            "/tmp/custom.sqlite".to_string(),
            "--quests".to_string(),
            "/tmp/quests.json".to_string(),
            "--dashboard-port".to_string(),
            "9191".to_string(),
        ])
        .unwrap();
        assert_eq!(config.listen, SocketAddr::from(([127, 0, 0, 1], 8089)));
        assert_eq!(config.db_path, PathBuf::from("/tmp/custom.sqlite"));
        assert_eq!(config.quests_file, PathBuf::from("/tmp/quests.json"));
        assert_eq!(config.dashboard_port, 9191);
    }

    #[test]
    fn rejects_public_bind_addresses() {
        let root = root();
        let error = Config::from_args([
            "--root".to_string(),
            root.path().display().to_string(),
            "--bind".to_string(),
            "8.8.8.8".to_string(),
        ])
        .unwrap_err();
        assert!(error.to_string().contains("private LAN or loopback"));
    }
}
