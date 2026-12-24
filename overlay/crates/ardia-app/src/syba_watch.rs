//! The whole-Mac watcher: a separate signed app inside this one, off until the person turns it on.
//! It keeps running after the browser closes and has its own menu-bar shield to pause or quit it.
use std::path::PathBuf;
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicU8, Ordering};

use crate::coordinator::AppCoordinator;

const UNKNOWN: u8 = 0;
const OFF: u8 = 1;
const ON: u8 = 2;
static LAST: AtomicU8 = AtomicU8::new(UNKNOWN);

#[derive(Debug, PartialEq, Eq)]
enum Step {
    Nothing,
    StartQuietly,
    ShowAndStart,
    Quit,
}

const fn step(last: u8, on: bool) -> Step {
    match (last, on) {
        (UNKNOWN, true) => Step::StartQuietly,
        (OFF, true) => Step::ShowAndStart,
        (ON, false) => Step::Quit,
        _ => Step::Nothing,
    }
}

fn bundled() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    let app = exe.parent()?.parent()?.join("Helpers/SYBA.app");
    app.is_dir().then_some(app)
}

fn run(program: &str, args: &[&str]) {
    let started = Command::new(program)
        .args(args)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn();
    match started {
        Ok(mut child) => {
            std::thread::spawn(move || child.wait());
        }
        Err(problem) => log::error!("[watch] {program} didn't start: {problem}"),
    }
}

impl AppCoordinator {
    pub(crate) fn reconcile_syba_watch(&self, on: bool) {
        if !cfg!(target_os = "macos") || self.config.background {
            return;
        }
        let last = LAST.swap(if on { ON } else { OFF }, Ordering::AcqRel);
        let step = step(last, on);
        if step == Step::Nothing {
            return;
        }
        let Some(app) = bundled() else {
            log::error!("[watch] the Mac watcher is missing from this copy");
            return;
        };
        let app = app.to_string_lossy();
        log::info!("[watch] {step:?}");
        match step {
            Step::StartQuietly => run("/usr/bin/open", &["-g", &app, "--args", "--background"]),
            Step::ShowAndStart => run("/usr/bin/open", &[&app]),
            Step::Quit => run("/usr/bin/pkill", &["-f", &format!("^{app}/Contents/MacOS/")]),
            Step::Nothing => {}
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn it_only_starts_when_the_person_asked_for_it() {
        assert_eq!(step(UNKNOWN, false), Step::Nothing);
        assert_eq!(step(OFF, false), Step::Nothing);
        assert_eq!(step(UNKNOWN, true), Step::StartQuietly);
        assert_eq!(step(OFF, true), Step::ShowAndStart);
        assert_eq!(step(ON, true), Step::Nothing);
        assert_eq!(step(ON, false), Step::Quit);
    }
}
