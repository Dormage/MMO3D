//! One offline Godot renderer per dashboard. It never touches the simulation
//! loop or the database, matching Java `WorldPreview`.

use std::fs::{self, OpenOptions};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::UNIX_EPOCH;

use base64::Engine;
use serde_json::{Map, Value, json};

use crate::config::Config;
use crate::ids::uuid_v4;

#[derive(Debug)]
pub enum PreviewError {
    Invalid(String),
    Internal(String),
}

#[derive(Debug, Clone, Default)]
struct Point {
    x: f64,
    height: f64,
    z: f64,
}

impl Point {
    fn valid(&self) -> bool {
        self.x.abs() < 10_000.0 && self.z.abs() < 10_000.0 && self.height.abs() < 10_000.0
    }
}

#[derive(Debug, Clone)]
struct Site {
    layer: Option<String>,
    key: Option<String>,
    point: Option<Point>,
    yaw: f64,
    index: i32,
}

#[derive(Debug, Clone)]
struct Draft {
    focus: Option<Point>,
    angle: f64,
    distance: f64,
    pitch: f64,
    sites: Option<Vec<Option<Site>>>,
}

#[derive(Debug, Default)]
pub struct WorldPreview {
    child: Option<Child>,
    dir: Option<PathBuf>,
    session: String,
    map: String,
    revision: i32,
}

impl Drop for WorldPreview {
    fn drop(&mut self) {
        self.close();
    }
}

fn gson_string(value: &Value) -> Option<String> {
    match value {
        Value::String(text) => Some(text.clone()),
        Value::Number(number) => Some(number.to_string()),
        Value::Bool(boolean) => Some(boolean.to_string()),
        _ => None,
    }
}

fn number_field(value: Option<&Value>, what: &str) -> Result<f64, PreviewError> {
    match value {
        None | Some(Value::Null) => Ok(0.0),
        Some(Value::Number(number)) => number.as_f64().ok_or_else(|| invalid_data(what)),
        Some(Value::String(text)) => text.parse::<f64>().map_err(|_| invalid_data(what)),
        Some(Value::Bool(boolean)) => {
            let _ = boolean;
            Err(invalid_data(what))
        }
        Some(_) => Err(invalid_data(what)),
    }
}

fn int_field(value: Option<&Value>, what: &str) -> Result<i32, PreviewError> {
    match value {
        None | Some(Value::Null) => Ok(0),
        Some(Value::Number(number)) => number
            .as_i64()
            .and_then(|number| i32::try_from(number).ok())
            .ok_or_else(|| invalid_data(what)),
        Some(Value::String(text)) => text.parse::<i32>().map_err(|_| invalid_data(what)),
        Some(_) => Err(invalid_data(what)),
    }
}

fn invalid_data(what: &str) -> PreviewError {
    let _ = what;
    PreviewError::Invalid("Invalid preview data.".to_string())
}

fn parse_point(value: Option<&Value>) -> Result<Option<Point>, PreviewError> {
    match value {
        None | Some(Value::Null) => Ok(None),
        Some(Value::Object(object)) => Ok(Some(Point {
            x: number_field(object.get("x"), "focus")?,
            height: number_field(object.get("height"), "focus")?,
            z: number_field(object.get("z"), "focus")?,
        })),
        Some(_) => Err(invalid_data("focus")),
    }
}

fn parse_site(value: &Value) -> Result<Option<Site>, PreviewError> {
    match value {
        Value::Null => Ok(None),
        Value::Object(object) => {
            let layer = match object.get("layer") {
                None | Some(Value::Null) => None,
                Some(value) => Some(gson_string(value).ok_or_else(|| invalid_data("layer"))?),
            };
            let key = match object.get("key") {
                None | Some(Value::Null) => None,
                Some(value) => Some(gson_string(value).ok_or_else(|| invalid_data("key"))?),
            };
            Ok(Some(Site {
                layer,
                key,
                point: parse_point(object.get("point"))?,
                yaw: number_field(object.get("yaw"), "yaw")?,
                index: int_field(object.get("index"), "index")?,
            }))
        }
        _ => Err(invalid_data("site")),
    }
}

fn parse_draft(value: Option<&Value>) -> Result<Option<Draft>, PreviewError> {
    match value {
        None | Some(Value::Null) => Ok(None),
        Some(Value::Object(object)) => {
            let sites = match object.get("sites") {
                None | Some(Value::Null) => None,
                Some(Value::Array(rows)) => {
                    let mut parsed = Vec::with_capacity(rows.len());
                    for row in rows {
                        parsed.push(parse_site(row)?);
                    }
                    Some(parsed)
                }
                Some(_) => return Err(invalid_data("sites")),
            };
            Ok(Some(Draft {
                focus: parse_point(object.get("focus"))?,
                angle: number_field(object.get("angle"), "angle")?,
                distance: number_field(object.get("distance"), "distance")?,
                pitch: number_field(object.get("pitch"), "pitch")?,
                sites,
            }))
        }
        Some(_) => Err(invalid_data("draft")),
    }
}

fn valid_site(site: &Site) -> bool {
    let Some(key) = site.key.as_deref() else {
        return false;
    };
    let key_valid = !key.is_empty()
        && key.len() <= 80
        && key
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_' || byte == b'-');
    let layer_valid = site
        .layer
        .as_deref()
        .is_some_and(|layer| matches!(layer, "layout" | "resources" | "npcs"));
    let point_valid = site.point.as_ref().is_some_and(Point::valid);
    key_valid && layer_valid && point_valid && site.yaw.is_finite()
}

fn serialized_draft(draft: &Draft, revision: i32) -> Value {
    let focus = draft.focus.as_ref().expect("validated focus");
    let mut sites = Vec::new();
    for site in draft.sites.as_ref().expect("validated sites") {
        let Some(site) = site else {
            continue;
        };
        let point = site.point.as_ref().expect("validated point");
        sites.push(json!({
            "layer": site.layer,
            "key": site.key,
            "point": {"x": point.x, "height": point.height, "z": point.z},
            "yaw": site.yaw,
            "index": site.index,
        }));
    }
    json!({
        "focus": {"x": focus.x, "height": focus.height, "z": focus.z},
        "angle": draft.angle,
        "distance": draft.distance,
        "pitch": draft.pitch,
        "sites": sites,
        "revision": revision,
    })
}

fn godot_command() -> String {
    if let Ok(value) = std::env::var("GODOT") {
        return value;
    }
    if let Ok(home) = std::env::var("HOME") {
        let local = Path::new(&home).join("Downloads/Godot_v4.7.2-stable_linux.x86_64");
        if is_executable(&local) {
            return local.display().to_string();
        }
    }
    "godot".to_string()
}

fn is_executable(path: &Path) -> bool {
    let Ok(metadata) = fs::metadata(path) else {
        return false;
    };
    if !metadata.is_file() {
        return false;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        metadata.permissions().mode() & 0o111 != 0
    }
    #[cfg(not(unix))]
    {
        true
    }
}

impl WorldPreview {
    pub fn request(
        &mut self,
        config: &Config,
        region: &str,
        body: &Map<String, Value>,
    ) -> Result<Value, PreviewError> {
        let action = match body.get("action") {
            None => String::new(),
            Some(value) => gson_string(value)
                .ok_or_else(|| PreviewError::Internal("invalid action".to_string()))?,
        };
        let start = action == "start";
        if !start {
            let session = match body.get("session") {
                None => None,
                Some(value) => Some(
                    gson_string(value)
                        .ok_or_else(|| PreviewError::Internal("invalid session".to_string()))?,
                ),
            };
            if self.child.is_none()
                || self.map != region
                || !body.contains_key("session")
                || session.as_deref() != Some(self.session.as_str())
            {
                return Err(PreviewError::Invalid("Preview session ended.".to_string()));
            }
        }
        if action == "close" {
            self.close();
            return Ok(json!({}));
        }
        if start || action == "update" {
            let draft = parse_draft(body.get("draft"))?;
            let valid_camera = draft.as_ref().is_some_and(|draft| {
                draft.focus.as_ref().is_some_and(Point::valid)
                    && (3.0..=90.0).contains(&draft.distance)
                    && (10.0..=89.0).contains(&draft.pitch)
                    && draft.angle.is_finite()
                    && draft
                        .sites
                        .as_ref()
                        .is_some_and(|sites| sites.len() <= 2208)
            });
            if !valid_camera {
                return Err(PreviewError::Invalid(
                    "Invalid preview camera or layout.".to_string(),
                ));
            }
            let draft = draft.expect("valid camera means a draft");
            if path_invalid(&draft) {
                return Err(PreviewError::Invalid(
                    "Invalid preview placement.".to_string(),
                ));
            }
            if start {
                self.close();
                let dir = std::env::temp_dir().join(format!("mmo-preview-{}", uuid_v4()));
                fs::create_dir(&dir).map_err(|error| PreviewError::Internal(error.to_string()))?;
                self.dir = Some(dir);
                self.session = uuid_v4();
                self.map = region.to_string();
                self.revision = 0;
            }
            let dir = self
                .dir
                .as_ref()
                .ok_or_else(|| PreviewError::Internal("preview directory missing".to_string()))?
                .clone();
            self.revision += 1;
            let data = serialized_draft(&draft, self.revision);
            let next = dir.join("next");
            let target = dir.join("draft.json");
            fs::write(&next, data.to_string())
                .map_err(|error| PreviewError::Internal(error.to_string()))?;
            fs::rename(&next, &target).map_err(|error| {
                let _ = fs::remove_file(&next);
                PreviewError::Internal(error.to_string())
            })?;
            if start {
                self.launch(config)?;
            }
            let _ = fs::remove_file(dir.join(format!("frame{}.jpg", self.revision - 1)));
        }
        let alive = self
            .child
            .as_mut()
            .is_some_and(|child| matches!(child.try_wait(), Ok(None)));
        if !alive {
            self.close();
            return Err(PreviewError::Invalid(
                "Godot preview closed. Check server/build/world-preview.log and the display."
                    .to_string(),
            ));
        }
        let mut result = Map::new();
        result.insert("session".to_string(), json!(self.session));
        result.insert("revision".to_string(), json!(self.revision));
        let frame = self
            .dir
            .as_ref()
            .map(|dir| dir.join(format!("frame{}.jpg", self.revision)));
        if let Some(frame) = frame
            && frame.exists()
        {
            let metadata =
                fs::metadata(&frame).map_err(|error| PreviewError::Internal(error.to_string()))?;
            let modified = metadata
                .modified()
                .map_err(|error| PreviewError::Internal(error.to_string()))?;
            let stamp = modified
                .duration_since(UNIX_EPOCH)
                .map(|duration| duration.as_millis() as i64)
                .unwrap_or(0);
            let same_stamp = match body.get("stamp") {
                Some(Value::Number(number)) => number.as_i64() == Some(stamp),
                Some(Value::String(text)) => text.parse::<i64>().ok() == Some(stamp),
                _ => false,
            };
            if !body.contains_key("stamp") || !same_stamp {
                let bytes =
                    fs::read(&frame).map_err(|error| PreviewError::Internal(error.to_string()))?;
                result.insert("stamp".to_string(), json!(stamp));
                result.insert(
                    "image".to_string(),
                    json!(base64::engine::general_purpose::STANDARD.encode(bytes)),
                );
            }
        }
        Ok(Value::Object(result))
    }

    fn launch(&mut self, config: &Config) -> Result<(), PreviewError> {
        let dir = self
            .dir
            .as_ref()
            .ok_or_else(|| PreviewError::Internal("preview directory missing".to_string()))?;
        let log_path = config.server_dir.join("build/world-preview.log");
        let log = match OpenOptions::new()
            .create(true)
            .write(true)
            .truncate(true)
            .open(&log_path)
        {
            Ok(file) => file,
            Err(_) => {
                self.close();
                return Err(PreviewError::Invalid(
                    "Could not launch Godot. Set GODOT to the executable path.".to_string(),
                ));
            }
        };
        let mut command = Command::new(godot_command());
        command
            .current_dir(&config.server_dir)
            .args([
                "--path",
                "..",
                "--windowed",
                "--resolution",
                "960x540",
                "--audio-driver",
                "Dummy",
                "--rendering-method",
                "gl_compatibility",
                "--script",
                "res://tools/world_preview.gd",
                "--",
                &format!("--region={}", self.map),
                "--nopop",
                "--temporary-bag",
                "--performance-3d",
            ])
            .env("MMO_PREVIEW_DIR", dir)
            .stdin(Stdio::null())
            .stdout(Stdio::from(
                log.try_clone()
                    .map_err(|error| PreviewError::Internal(error.to_string()))?,
            ))
            .stderr(Stdio::from(log));
        match command.spawn() {
            Ok(child) => {
                self.child = Some(child);
                Ok(())
            }
            Err(_) => {
                self.close();
                Err(PreviewError::Invalid(
                    "Could not launch Godot. Set GODOT to the executable path.".to_string(),
                ))
            }
        }
    }

    pub fn close(&mut self) {
        if let Some(mut child) = self.child.take() {
            if matches!(child.try_wait(), Ok(None)) {
                let _ = child.kill();
            }
            let _ = child.wait();
        }
        if let Some(dir) = self.dir.take() {
            if let Ok(entries) = fs::read_dir(&dir) {
                for entry in entries.flatten() {
                    let _ = fs::remove_file(entry.path());
                }
            }
            let _ = fs::remove_dir(&dir);
        }
    }
}

fn path_invalid(draft: &Draft) -> bool {
    let sites = draft.sites.as_ref().expect("validated sites");
    sites
        .iter()
        .any(|site| site.as_ref().is_none_or(|site| !valid_site(site)))
}
