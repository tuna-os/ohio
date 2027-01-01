//! Running the password managers' own programs.

use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

use gio::prelude::*;
use rustix::process::{getrlimit, setrlimit, Resource, Rlimit};
use zeroize::Zeroizing;

/// Most of a program's output that is read: a big vault's list.
const MAX_OUTPUT: u64 = 64 * 1024 * 1024;
const MAX_ERROR: u64 = 64 * 1024;
/// Homebrew's programs, which an extension's fixed `PATH` leaves out.
const BREW: &str = "/home/linuxbrew/.linuxbrew/bin";

/// `bw` reserves over 10 GiB of address space for its WebAssembly module and
/// uses little of it. The shell lets an extension with no sandbox lift its
/// 2 GiB for that (tuna-desktop docs/extensions.md).
pub fn lift_address_space() {
    let maximum = getrlimit(Resource::As).maximum;
    let limit = Rlimit {
        current: maximum,
        maximum,
    };
    if let Err(error) = setrlimit(Resource::As, limit) {
        eprintln!("tuna-ext-passwords: address space limit: {error}");
    }
}

/// `name` in `PATH` or among Homebrew's programs.
pub fn find(name: &str) -> Option<PathBuf> {
    let path = std::env::var_os("PATH").unwrap_or_default();
    std::env::split_paths(&path)
        .chain([PathBuf::from(BREW)])
        .map(|dir| dir.join(name))
        .find(|file| file.is_absolute() && file.is_file())
}

/// Whether the Flatpak app `id` is installed, for everyone or the user.
pub fn has_flatpak(id: &str) -> bool {
    let user = std::env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .or_else(|| Some(Path::new(&std::env::var_os("HOME")?).join(".local/share")));
    [Some(PathBuf::from("/var/lib")), user]
        .into_iter()
        .flatten()
        .any(|dir| dir.join("flatpak/app").join(id).join("current").exists())
}

pub struct Output {
    pub success: bool,
    pub stdout: Zeroizing<Vec<u8>>,
    /// What the program said about a failure.
    pub error: String,
}

impl Output {
    pub fn text(&self) -> Zeroizing<String> {
        let text = std::str::from_utf8(&self.stdout).unwrap_or_default();
        Zeroizing::new(text.trim_end_matches(['\r', '\n']).to_owned())
    }
}

/// Run `command` (a program and its first arguments) with `args`, and
/// `secrets` in its environment: other users can read a process's arguments,
/// not its environment. `None` when it can't start or takes longer than
/// `timeout`.
pub fn run(
    command: &[String],
    args: &[&str],
    secrets: &[(&str, &str)],
    timeout: Duration,
) -> Option<Output> {
    let (program, first) = command.split_first()?;
    let mut child = Command::new(program)
        .args(first)
        .args(args)
        .envs(secrets.iter().copied())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .ok()?;
    let out = read(child.stdout.take()?, MAX_OUTPUT);
    let error = read(child.stderr.take()?, MAX_ERROR);
    let deadline = Instant::now() + timeout;
    let status = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status,
            Ok(None) if Instant::now() < deadline => std::thread::sleep(Duration::from_millis(20)),
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                return None;
            }
        }
    };
    Some(Output {
        success: status.success(),
        stdout: out.join().ok()?,
        error: String::from_utf8_lossy(&error.join().ok()?).into_owned(),
    })
}

fn read(from: impl Read + Send + 'static, max: u64) -> std::thread::JoinHandle<Zeroizing<Vec<u8>>> {
    std::thread::spawn(move || {
        let mut all = Zeroizing::new(Vec::new());
        let _ = from.take(max).read_to_end(&mut all);
        all
    })
}

/// Start a program that has a window. The extension has no display, but the
/// user's service manager knows the session's.
pub fn open(command: &[String]) -> bool {
    let start = |program: &str, first: &[&str]| {
        Command::new(program)
            .args(first)
            .args(command)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .is_ok_and(|status| status.success())
    };
    start(
        "systemd-run",
        &["--user", "--quiet", "--collect", "--slice=app.slice", "--"],
    )
}

pub fn open_app(app: &gio::AppInfo) -> bool {
    let Some(id) = app.id() else { return false };
    let file = glib::system_data_dirs()
        .into_iter()
        .chain([glib::user_data_dir()])
        .map(|dir| dir.join("applications").join(&id))
        .find(|file| file.is_file());
    match file {
        Some(file) => open(&[
            "gio".into(),
            "launch".into(),
            file.to_string_lossy().into_owned(),
        ]),
        None => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sh(script: &str) -> Vec<String> {
        ["/bin/sh", "-c", script].map(str::to_owned).to_vec()
    }

    #[test]
    fn a_program_gets_secrets_in_its_environment_only() {
        let out = run(
            &sh("printf '%s|%s\\n' \"$KEY\" \"$*\"; echo no >&2; exit 3"),
            &["sh", "list"],
            &[("KEY", "s3cret")],
            Duration::from_secs(5),
        )
        .unwrap();
        assert!(!out.success);
        assert_eq!(*out.text(), "s3cret|list");
        assert_eq!(out.error, "no\n");
    }

    #[test]
    fn a_program_that_hangs_is_ended() {
        let start = Instant::now();
        assert!(run(
            &["/bin/sleep".to_owned()],
            &["20"],
            &[],
            Duration::from_millis(100)
        )
        .is_none());
        assert!(start.elapsed() < Duration::from_secs(5));
        assert!(run(
            &["/nonexistent".to_owned()],
            &[],
            &[],
            Duration::from_secs(1)
        )
        .is_none());
        assert!(run(&[], &[], &[], Duration::from_secs(1)).is_none());
    }
}
