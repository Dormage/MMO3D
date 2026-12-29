//! The only navigation startup path. Validate every region before publishing
//! so a failed Godot export leaves the previous maps intact.

use std::collections::{HashMap, HashSet};
use std::fs::{File, OpenOptions};
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

use anyhow::{Context, bail};
use sha2::{Digest, Sha256};

use crate::config::Config;
use crate::game::models::nav::NavigationMap;
use crate::ids::uuid_v4;

const SOURCE_FILES: [&str; 13] = [
    "scripts/region_map.gd",
    "scripts/game_controller.gd",
    "scripts/nav_world.gd",
    "scripts/glb_util.gd",
    "scripts/town_services.gd",
    "scripts/town_furniture.gd",
    "player.tscn",
    "tools/export_navigation.gd",
    "scripts/player_controller.gd",
    "scripts/town_terrain_collision.gd",
    "scripts/deck_box_index.gd",
    "data/regions.json",
    "scripts/bazaar_west_gate.gd",
];

pub fn start(config: &Config) -> anyhow::Result<HashMap<String, NavigationMap>> {
    std::fs::create_dir_all(&config.maps_dir)
        .with_context(|| format!("creating {}", config.maps_dir.display()))?;
    std::fs::create_dir_all(&config.build_dir)
        .with_context(|| format!("creating {}", config.build_dir.display()))?;
    let lock_path = config.build_dir.join("export.lock");
    let lock_file = OpenOptions::new()
        .create(true)
        .write(true)
        .truncate(false)
        .open(&lock_path)
        .with_context(|| format!("opening {}", lock_path.display()))?;
    match lock_file.try_lock() {
        Ok(()) => {}
        Err(std::fs::TryLockError::WouldBlock) => bail!("Navigation export already running"),
        Err(std::fs::TryLockError::Error(error)) => return Err(error.into()),
    }
    let stage = create_stage(&config.build_dir)?;
    let result = run_start(config, &stage);
    for id in crate::content::regions::ALL {
        let _ = std::fs::remove_file(stage.join(format!("{id}.nav")));
        let _ = std::fs::remove_file(stage.join(format!("{id}.sha256")));
    }
    let _ = std::fs::remove_dir(&stage);
    drop(lock_file);
    result
}

fn run_start(config: &Config, stage: &Path) -> anyhow::Result<HashMap<String, NavigationMap>> {
    let mut hits = HashMap::new();
    for id in crate::content::regions::ALL {
        let digest = source_digest(&config.root, id)?;
        if let Some(map) = cached(&config.maps_dir, id, &digest) {
            hits.insert(id.to_string(), map);
            continue;
        }
        export(config, id, stage)?;
        if source_digest(&config.root, id)? != digest {
            bail!("{id} changed during export");
        }
        let stamp = stamp(&digest, &stage.join(format!("{id}.nav")))?;
        std::fs::write(stage.join(format!("{id}.sha256")), stamp)?;
    }
    publish(stage, &config.maps_dir, hits)
}

fn create_stage(build: &Path) -> anyhow::Result<PathBuf> {
    for _ in 0..16 {
        let path = build.join(format!("export-{}-{}", std::process::id(), uuid_v4()));
        match std::fs::create_dir(&path) {
            Ok(()) => return Ok(path),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => continue,
            Err(error) => return Err(error.into()),
        }
    }
    bail!("Could not create a navigation export directory")
}

/// The stamp hashes both the selected sources and the exported map bytes.
pub(crate) fn stamp(source: &str, nav: &Path) -> anyhow::Result<String> {
    let mut file = File::open(nav).with_context(|| format!("opening {}", nav.display()))?;
    let mut sha = Sha256::new();
    std::io::copy(&mut file, &mut sha)?;
    Ok(format!("{source}\n{}\n", hex::encode(sha.finalize())))
}

fn cached(cache: &Path, id: &str, source: &str) -> Option<NavigationMap> {
    let nav = cache.join(format!("{id}.nav"));
    let hash = cache.join(format!("{id}.sha256"));
    if !nav.is_file() || !hash.is_file() {
        return None;
    }
    let loaded = (|| -> anyhow::Result<Option<NavigationMap>> {
        if std::fs::read_to_string(&hash)? != stamp(source, &nav)? {
            return Ok(None);
        }
        let map = NavigationMap::load(&nav)?;
        Ok(if map.region() == id && map.portal().is_some() {
            Some(map)
        } else {
            None
        })
    })();
    match loaded {
        Ok(map) => map,
        Err(error) => {
            println!("{id}: cache unreadable, rebuilding: {error}");
            None
        }
    }
}

/// Hash source bytes as well as output so same-size replacement assets cannot
/// hit stale timestamp caches in the Godot importer.
pub(crate) fn source_digest(root: &Path, id: &str) -> anyhow::Result<String> {
    let mut files: Vec<String> = Vec::new();
    files.push(format!("scenes/region_{id}.tscn"));
    for file in SOURCE_FILES.iter().take(7) {
        files.push((*file).to_string());
    }
    for file in SOURCE_FILES.iter().skip(7).take(5) {
        files.push((*file).to_string());
    }
    let scene_path = root.join(&files[0]);
    let scene = std::fs::read_to_string(&scene_path)
        .with_context(|| format!("reading {}", scene_path.display()))?;
    let mut search = 0;
    while let Some(relative) = scene[search..].find("res://") {
        let start = search + relative + "res://".len();
        let Some(close) = scene[start..].find('"') else {
            break;
        };
        let end = start + close;
        let candidate = &scene[start..end];
        if let Some(found) = candidate.rfind(".glb")
            && found > 0
        {
            files.push(candidate[..found + 4].to_string());
        }
        search = end + 1;
    }
    if id != "town" {
        files.push("scripts/island_ground_cover.gd".to_string());
    }
    match id {
        "town" => {
            files.push("scripts/town_outskirts.gd".to_string());
            files.push("assets/worlds/town/greenmarch.json".to_string());
        }
        "dragon_lair" => files.push("scripts/dragon_lair.gd".to_string()),
        "wetlands" => {
            files.push("scripts/wetland_landscape.gd".to_string());
            files.push("scripts/wetland_spans.gd".to_string());
            files.push("assets/worlds/wetlands/marsh.png".to_string());
        }
        "pines" => {
            files.push("scripts/island_landscape.gd".to_string());
            files.push("scripts/island_crossings.gd".to_string());
            files.push("scripts/island_sanctums.gd".to_string());
            files.push("scripts/island_rim.gd".to_string());
            files.push("assets/worlds/island/meadow.png".to_string());
        }
        "island" => files.push("scripts/sky_gardens.gd".to_string()),
        "graveyard" => {
            files.push("scripts/graveyard.gd".to_string());
            files.push("assets/worlds/graveyard/moor.png".to_string());
            files.push("assets/worlds/graveyard/obstacles.json".to_string());
        }
        "desert" => files.push("scripts/bazaar.gd".to_string()),
        "ruins2" => {
            files.push("scripts/second_city.gd".to_string());
            files.push("scripts/city_gates.gd".to_string());
            files.push("assets/worlds/ruins2/roads.png".to_string());
        }
        _ => {}
    }
    let mut sha = Sha256::new();
    for file in &files {
        let path = root.join(file);
        let mut input =
            File::open(&path).with_context(|| format!("reading source {}", path.display()))?;
        let mut buffer = [0_u8; 65_536];
        loop {
            let read = input.read(&mut buffer)?;
            if read == 0 {
                break;
            }
            sha.update(&buffer[..read]);
        }
    }
    Ok(hex::encode(sha.finalize()))
}

fn export(config: &Config, id: &str, stage: &Path) -> anyhow::Result<()> {
    println!("{id}: cache miss, rebuilding geometry");
    let log_path = config.build_dir.join(format!("{id}.log"));
    let log =
        File::create(&log_path).with_context(|| format!("creating {}", log_path.display()))?;
    let stderr = log.try_clone()?;
    let godot = std::env::var("GODOT").unwrap_or_else(|_| "godot".to_string());
    let mut command = Command::new(&godot);
    command
        .current_dir(&config.root)
        .arg("--headless")
        .arg("--fixed-fps")
        .arg("60")
        .arg("--script")
        .arg("tools/export_navigation.gd")
        .arg("--")
        .arg("--temporary-bag");
    if id != "town" {
        command.arg(format!("--region={id}"));
    }
    command
        .arg("--rebake")
        .arg("--no-nav-cache")
        .arg("--no-stitch-cache")
        .env("NAV_EXPORT_DIR", stage)
        .stdout(Stdio::from(log))
        .stderr(Stdio::from(stderr));
    let mut child = command
        .spawn()
        .with_context(|| format!("starting Godot export for {id} using {godot}"))?;
    let deadline = Instant::now() + Duration::from_secs(5 * 60);
    let status = loop {
        match child.try_wait()? {
            Some(status) => break status,
            None if Instant::now() >= deadline => {
                let _ = child.kill();
                let _ = child.wait();
                bail!("Export timeout: {}", log_path.display());
            }
            None => std::thread::sleep(Duration::from_millis(100)),
        }
    };
    let output = std::fs::read_to_string(&log_path)
        .with_context(|| format!("reading {}", log_path.display()))?;
    if !status.success()
        || output.contains("ERROR:")
        || !output.contains(&format!("EXPORTED {id} "))
    {
        bail!("Export failed: {}", log_path.display());
    }
    Ok(())
}

fn publish(
    stage: &Path,
    cache: &Path,
    mut hits: HashMap<String, NavigationMap>,
) -> anyhow::Result<HashMap<String, NavigationMap>> {
    let mut loaded = HashMap::new();
    let mut rebuilt = HashSet::new();
    for id in crate::content::regions::ALL {
        if let Some(map) = hits.remove(id) {
            loaded.insert(id.to_string(), map);
            continue;
        }
        let candidate = stage.join(format!("{id}.nav"));
        let map = NavigationMap::load(&candidate)?;
        if map.region() != id || !stage.join(format!("{id}.sha256")).is_file() {
            bail!("Unexpected export for {id}");
        }
        if map.portal().is_none() {
            bail!("Unreachable teleporter in {id}");
        }
        loaded.insert(id.to_string(), map);
        rebuilt.insert(id.to_string());
    }
    for id in crate::content::regions::ALL {
        if !rebuilt.contains(id) {
            println!("{id}: verified cache ({} surfaces)", loaded[id].size());
            continue;
        }
        let result = replace_if_changed(stage, cache, &format!("{id}.nav"))?;
        replace_if_changed(stage, cache, &format!("{id}.sha256"))?;
        println!("{id}: {result} ({} surfaces)", loaded[id].size());
    }
    Ok(loaded)
}

fn replace_if_changed(stage: &Path, cache: &Path, name: &str) -> anyhow::Result<&'static str> {
    let candidate = stage.join(name);
    let target = cache.join(name);
    let existed = target.exists();
    if existed {
        let left = std::fs::read(&candidate)?;
        let right = std::fs::read(&target)?;
        if left == right {
            return Ok("unchanged");
        }
    }
    std::fs::rename(&candidate, &target)?;
    Ok(if existed { "updated" } else { "created" })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn source_digest_reads_the_scene_assets_and_region_extras() {
        let root = tempfile::tempdir().unwrap();
        let files = [
            "scenes/region_town.tscn",
            "scripts/region_map.gd",
            "scripts/game_controller.gd",
            "scripts/nav_world.gd",
            "scripts/glb_util.gd",
            "scripts/town_services.gd",
            "scripts/town_furniture.gd",
            "player.tscn",
            "tools/export_navigation.gd",
            "scripts/player_controller.gd",
            "scripts/town_terrain_collision.gd",
            "scripts/deck_box_index.gd",
            "data/regions.json",
            "scripts/town_outskirts.gd",
            "assets/worlds/town/greenmarch.json",
            "assets/test.glb",
        ];
        for file in files {
            let path = root.path().join(file);
            std::fs::create_dir_all(path.parent().unwrap()).unwrap();
            let body = if file.ends_with(".tscn") {
                r#""res://assets/test.glb""#
            } else {
                file
            };
            std::fs::write(path, body).unwrap();
        }
        let first = source_digest(root.path(), "town").unwrap();
        assert_eq!(first.len(), 64);
        assert_eq!(first, source_digest(root.path(), "town").unwrap());
        std::fs::write(root.path().join("assets/test.glb"), b"changed").unwrap();
        assert_ne!(first, source_digest(root.path(), "town").unwrap());
    }

    #[test]
    #[ignore = "reads every navigation source asset; run after changing maps or the exporter"]
    fn checked_in_stamps_match_current_sources() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        for region in crate::content::regions::ALL {
            let digest = source_digest(&root, region).unwrap();
            let stamp = std::fs::read_to_string(
                root.join("backend_v2/maps")
                    .join(format!("{region}.sha256")),
            )
            .unwrap();
            let expected = stamp.lines().next().unwrap();
            assert_eq!(digest, expected, "{region}");
        }
    }

    #[test]
    fn stamp_matches_the_java_line_format() {
        let directory = tempfile::tempdir().unwrap();
        let nav = directory.path().join("map.nav");
        std::fs::write(&nav, b"data").unwrap();
        let text = stamp("digest", &nav).unwrap();
        let mut lines = text.lines();
        assert_eq!(lines.next(), Some("digest"));
        assert_eq!(lines.next().unwrap().len(), 64);
        assert_eq!(lines.next(), None);
    }
}
