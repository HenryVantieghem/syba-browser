use std::path::{Path, PathBuf};
use std::sync::OnceLock;

use ardia_engine::EngineProfileId;
use ardia_state::ProfileId;
use serde_json::{Value, json};

use crate::coordinator::AppCoordinator;

pub const EXTENSION_ID: &str = "@SHIELD_ID@";
const FOLDER: &str = "syba-shield";
const ICON: &str = concat!("data:image/png;base64,", include_str!("syba_shield_icon.b64"));

fn bundled_in(resources: &Path) -> Option<PathBuf> {
    let path = resources.join("Extensions").join(FOLDER);
    path.join("manifest.json").is_file().then_some(path)
}

fn bundled() -> Option<&'static PathBuf> {
    static PATH: OnceLock<Option<PathBuf>> = OnceLock::new();
    PATH.get_or_init(|| {
        let exe = std::env::current_exe().ok()?;
        let dir = exe.parent()?;
        bundled_in(&dir.join("Resources")).or_else(|| bundled_in(&dir.parent()?.join("Resources")))
    })
    .as_ref()
}

fn row() -> Value {
    json!({
        "id": EXTENSION_ID,
        "name": "SYBA Shield",
        "icon": ICON,
        "enabled": true,
        "pinned": true,
        "pinnedIndex": 0,
        "hasAction": true,
        "actionTitle": "SYBA Shield",
        "mayModify": false,
        "incognito": true,
        "sidePanel": "sidepanel/sidepanel.html",
    })
}

pub(crate) fn with_row(rows: &[Value]) -> Vec<Value> {
    if bundled().is_none() {
        return rows.to_vec();
    }
    std::iter::once(row())
        .chain(
            rows.iter()
                .filter(|row| row.get("id").and_then(Value::as_str) != Some(EXTENSION_ID))
                .cloned(),
        )
        .collect()
}

impl AppCoordinator {
    pub(crate) fn syba_shield_profile_loaded(&self, profile: &ProfileId, id: EngineProfileId) {
        if profile.is_incognito() {
            return;
        }
        let Some(path) = bundled() else {
            log::error!("[shield] SYBA Shield is missing from this copy; pages open without it");
            return;
        };
        let Some(engine) = self.engine() else {
            return;
        };
        let reply = engine.load_component_extension(id, &path.to_string_lossy());
        self.spawn(async move {
            match reply.await {
                Ok(Some(loaded)) if loaded == EXTENSION_ID => {
                    log::info!("[shield] on for profile {id}");
                }
                other => log::error!("[shield] didn't load for profile {id}: {other:?}"),
            }
        });
    }

    pub(crate) fn open_syba_page(&self, url: &str) {
        if let Err(problem) = self.open_in_tab_of(None, url) {
            log::warn!("[account] couldn't open the sign-in page: {problem}");
        }
    }
}
