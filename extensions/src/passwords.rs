//! Logins of Bitwarden and 1Password in the overview's search
//! (extensions/README.md, "Passwords"): `pw github` lists the logins that
//! have every word typed, and choosing one copies its password. A last word
//! `user` or `code` copies the user name or the one-time code instead.
//!
//! Each manager is a [`Vault`], reached only through its maker's own
//! command-line program: [`bitwarden`] through `bw`, [`onepassword`] through
//! `op`. While a vault is open the extension knows its logins' names, user
//! names and web addresses. A password is fetched only when its row is
//! chosen, and goes straight to the shell's `copy-secret` (tuna-desktop
//! docs/extensions.md, "Copying a secret"). Nothing is written to disk.
//!
//! One thread does everything in turn ([`run`]). It sleeps without a timeout
//! unless a vault is open, and starts no program before the first search.

pub mod bitwarden;
pub mod onepassword;
pub mod program;
pub mod prompt;

use std::io;
use std::sync::mpsc::{self, RecvTimeoutError};
use std::time::{Duration, Instant};

use gio::prelude::*;
use tuna_extension::limits::{valid_key, valid_text, MAX_SEARCH_RESULTS, MAX_TEXT};
use tuna_extension::protocol::{
    Event, NotifyAction, Request, SearchResult, SecretText, FEATURE_COPY_SECRET,
};
use tuna_extension::sdk::Extension;
use zeroize::Zeroizing;

use prompt::Ask;

pub const ID: &str = "org.tuna.extensions.Passwords";
pub const SCHEMA: &str = "org.tuna.extensions.passwords";
const LOCK_MINUTES: &str = "lock-minutes";
const ICON: &str = "dialog-password-symbolic";
const LOCKED_ICON: &str = "changes-prevent-symbolic";
/// The shell takes a secret within `CHOICE_SECONDS` of the choice; say that
/// it took too long a little before.
const TOO_LATE: Duration = Duration::from_secs(tuna_extension::limits::CHOICE_SECONDS - 5);

/// A secret, overwritten when it is dropped.
pub type Secret = Zeroizing<String>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum State {
    /// Its program isn't installed.
    Missing,
    /// No account is signed in to the program.
    SignedOut,
    Locked,
    Unlocked,
}

/// What the extension knows of a login: never a secret.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Login {
    pub id: String,
    pub name: String,
    pub user: String,
    /// Hosts of its web addresses.
    pub hosts: String,
    /// Whether it has a one-time code; `None` when the manager doesn't say
    /// before it is asked.
    pub code: Option<bool>,
    /// The manager's own "ask for the master password again" mark.
    pub ask_again: bool,
    /// What the vault needs to find it again.
    pub place: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Part {
    Password,
    User,
    Code,
}

impl Part {
    fn key(self) -> &'static str {
        match self {
            Part::Password => "password",
            Part::User => "user",
            Part::Code => "code",
        }
    }

    fn from_key(key: &str) -> Option<Self> {
        [Part::Password, Part::User, Part::Code]
            .into_iter()
            .find(|part| part.key() == key)
    }

    fn title(self) -> &'static str {
        match self {
            Part::Password => "Password",
            Part::User => "User Name",
            Part::Code => "One-Time Code",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Trouble {
    /// The user closed the question: say nothing.
    Cancelled,
    /// The vault locked since.
    Locked,
    /// A sentence for the user.
    Failed(String),
}

impl Trouble {
    pub fn failed(text: impl Into<String>) -> Self {
        Trouble::Failed(text.into())
    }
}

/// One password manager.
pub trait Vault {
    /// Stable, in result ids and settings.
    fn key(&self) -> &'static str;
    fn name(&self) -> &'static str;
    fn state(&mut self) -> State;
    /// Ask the user, and read the logins' names.
    fn unlock(&mut self, ask: &dyn Ask) -> Result<(), Trouble>;
    /// Fetch what changed on the server since; slow, and may fail unnoticed.
    fn refresh(&mut self) {}
    fn lock(&mut self);
    /// Whether it holds anything that a lock must take away.
    fn open(&self) -> bool;
    fn logins(&self) -> &[Login];
    fn secret(&mut self, login: &Login, part: Part, ask: &dyn Ask) -> Result<Secret, Trouble>;
    /// Help the user sign in; the returned text is shown to them, if any.
    fn sign_in(&self) -> Option<&'static str>;
    fn sign_in_subtitle(&self) -> &'static str;
    fn unlock_subtitle(&self) -> &'static str;
    /// Desktop files of its app, the preferred one first.
    fn apps(&self) -> &'static [&'static str];
}

/// What a chosen row led to.
#[derive(Debug, PartialEq, Eq)]
pub enum Done {
    Nothing,
    Copy { text: Secret, title: String },
    Tell(Notice),
}

#[derive(Debug, Default, PartialEq, Eq)]
pub struct Notice {
    pub title: String,
    pub body: String,
    pub actions: Vec<(String, String)>,
}

fn tell(title: impl Into<String>, body: impl Into<String>) -> Done {
    Done::Tell(Notice {
        title: title.into(),
        body: body.into(),
        actions: Vec::new(),
    })
}

/// The extension with no shell and no clock of its own.
pub struct Desk {
    vaults: Vec<Box<dyn Vault>>,
    /// The words of the last search that found a closed vault.
    wanted: Vec<String>,
}

impl Desk {
    pub fn new(vaults: Vec<Box<dyn Vault>>) -> Self {
        Self {
            vaults,
            wanted: Vec::new(),
        }
    }

    /// Whether any vault is open, so that it must be locked some time.
    pub fn open(&self) -> bool {
        self.vaults.iter().any(|v| v.open())
    }

    pub fn lock(&mut self) {
        for vault in &mut self.vaults {
            vault.lock();
        }
        self.wanted.clear();
    }

    pub fn refresh(&mut self) {
        for vault in &mut self.vaults {
            vault.refresh();
        }
    }

    /// The rows for `terms`, lowercase words from the shell.
    pub fn search(
        &mut self,
        terms: &[String],
        installed: &dyn Fn(&str) -> bool,
    ) -> Vec<SearchResult> {
        let (words, part) = split(terms);
        if words.is_empty() {
            return Vec::new();
        }
        let mut rows = Vec::new();
        let mut found: Vec<(bool, &Login, &dyn Vault)> = Vec::new();
        let mut closed = false;
        for vault in &mut self.vaults {
            let (key, name) = (vault.key(), vault.name());
            match vault.state() {
                State::Missing => {}
                State::SignedOut => rows.push(row(
                    format!("{key}:sign-in"),
                    format!("Sign In to {name}"),
                    vault.sign_in_subtitle(),
                    ICON,
                )),
                State::Locked => {
                    closed = true;
                    rows.push(row(
                        format!("{key}:unlock"),
                        format!("Unlock {name}"),
                        vault.unlock_subtitle(),
                        LOCKED_ICON,
                    ));
                }
                State::Unlocked => {
                    if words == ["lock"] {
                        rows.push(row(
                            format!("{key}:lock"),
                            format!("Lock {name}"),
                            "Forget its logins until you unlock it again",
                            LOCKED_ICON,
                        ));
                    }
                }
            }
        }
        for vault in &self.vaults {
            for login in vault.logins() {
                if let Some(first) = matches(login, words, part) {
                    found.push((first, login, vault.as_ref()));
                }
            }
        }
        // Names that start with the first word, then by name.
        found.sort_by_cached_key(|(first, login, _)| (!first, login.name.to_lowercase()));
        let several = self.vaults.iter().filter(|v| v.open()).count() > 1;
        // A closed vault's row stays in view under a full list.
        let room = MAX_SEARCH_RESULTS.saturating_sub(rows.len());
        let logins: Vec<SearchResult> = found
            .into_iter()
            .take(room)
            .map(|(_, login, vault)| login_row(login, vault, part, several))
            .collect();
        rows.splice(0..0, logins);
        for vault in &self.vaults {
            let asked = words.len() == 1 && words[0].len() > 2;
            let app = vault.apps().iter().find(|app| installed(app));
            if let (true, true, Some(_)) = (
                asked,
                vault.name().to_lowercase().starts_with(&words[0]),
                app,
            ) {
                rows.push(row(
                    format!("{}:open", vault.key()),
                    format!("Open {}", vault.name()),
                    "See and change your passwords",
                    ICON,
                ));
            }
        }
        rows.truncate(MAX_SEARCH_RESULTS);
        if closed {
            self.wanted = terms.to_vec();
        }
        rows
    }

    /// The user chose the row or button `id`.
    pub fn choose(&mut self, id: &str, ask: &dyn Ask, open: &dyn Fn(&[&str]) -> bool) -> Done {
        let mut words = id.splitn(3, ':');
        let (key, verb, login) = (words.next(), words.next(), words.next());
        let Some(at) = self.vaults.iter().position(|v| Some(v.key()) == key) else {
            return Done::Nothing;
        };
        let name = self.vaults[at].name();
        match (verb.unwrap_or_default(), login) {
            ("unlock", None) => match self.vaults[at].unlock(ask) {
                Ok(()) => self.unlocked(name),
                Err(trouble) => told(format!("{name} Is Still Locked"), trouble),
            },
            ("sign-in", None) => match self.vaults[at].sign_in() {
                Some(help) => tell(format!("Sign In to {name}"), help),
                None => Done::Nothing,
            },
            ("lock", None) => {
                self.vaults[at].lock();
                tell(format!("{name} Is Locked"), "")
            }
            ("open", None) => {
                if open(self.vaults[at].apps()) {
                    Done::Nothing
                } else {
                    tell(format!("{name} Didn’t Open"), "")
                }
            }
            (part, Some(login)) => {
                let Some(part) = Part::from_key(part) else {
                    return Done::Nothing;
                };
                let vault = &mut self.vaults[at];
                let Some(login) = vault.logins().iter().find(|l| l.id == login).cloned() else {
                    return tell(format!("{name} Is Locked"), "Search again to unlock it.");
                };
                match vault.secret(&login, part, ask) {
                    Ok(text) if text.is_empty() => tell(
                        format!("No {} for {}", part.title(), login.name),
                        format!("{name} has none for this login."),
                    ),
                    Ok(text) => Done::Copy {
                        text,
                        title: format!("{} {} Copied", login.name, part.title()),
                    },
                    Err(trouble) => {
                        told(format!("No {} for {}", part.title(), login.name), trouble)
                    }
                }
            }
            _ => Done::Nothing,
        }
    }

    /// What the user had looked for, on buttons: the overview is closed by now.
    fn unlocked(&mut self, name: &str) -> Done {
        let terms = std::mem::take(&mut self.wanted);
        let actions = self
            .search(&terms, &|_| false)
            .into_iter()
            .filter(|row| row.id.splitn(3, ':').count() == 3)
            .take(tuna_extension::limits::MAX_NOTIFY_ACTIONS)
            .map(|row| (row.id, row.label))
            .collect::<Vec<_>>();
        let body = if actions.is_empty() {
            "Type pw and part of a name in the overview."
        } else {
            "Choose what to copy, or search again."
        };
        Done::Tell(Notice {
            title: format!("{name} Is Unlocked"),
            body: body.to_owned(),
            actions,
        })
    }
}

fn told(title: String, trouble: Trouble) -> Done {
    match trouble {
        Trouble::Cancelled => Done::Nothing,
        Trouble::Locked => tell(
            title,
            "It locked in the meantime. Search again to unlock it.",
        ),
        Trouble::Failed(why) => tell(title, why),
    }
}

/// The words to look for, and what the last one asks for.
fn split(terms: &[String]) -> (&[String], Part) {
    match terms.split_last() {
        Some((last, words)) if !words.is_empty() => match last.as_str() {
            "user" => (words, Part::User),
            "code" => (words, Part::Code),
            _ => (terms, Part::Password),
        },
        _ => (terms, Part::Password),
    }
}

/// `Some` when `login` has every word; true when its name starts with the
/// first.
fn matches(login: &Login, words: &[String], part: Part) -> Option<bool> {
    if part == Part::Code && login.code == Some(false)
        || part == Part::User && login.user.is_empty()
    {
        return None;
    }
    let name = login.name.to_lowercase();
    let all = format!("{name}\n{}\n{}", login.user, login.hosts).to_lowercase();
    words
        .iter()
        .all(|word| all.contains(word.as_str()))
        .then(|| name.starts_with(words[0].as_str()))
}

fn login_row(login: &Login, vault: &dyn Vault, part: Part, several: bool) -> SearchResult {
    let mut facts = Vec::new();
    match part {
        Part::Password => {}
        Part::User => facts.push("User name"),
        Part::Code => facts.push("One-time code"),
    }
    if !login.user.is_empty() {
        facts.push(&login.user);
    }
    if several || facts.is_empty() {
        facts.push(vault.name());
    }
    row(
        format!("{}:{}:{}", vault.key(), part.key(), login.id),
        login.name.clone(),
        &facts.join(" · "),
        ICON,
    )
}

fn row(id: String, label: String, subtitle: &str, icon: &str) -> SearchResult {
    SearchResult {
        id,
        label: line(&label),
        subtitle: line(subtitle),
        icon: icon.to_owned(),
    }
}

/// `text` as the shell takes it: one line, no controls, bounded.
pub fn line(text: &str) -> String {
    let mut out = String::new();
    for c in text.chars() {
        let mut buffer = [0; 4];
        let c = if valid_text(c.encode_utf8(&mut buffer), 4, false) {
            c
        } else {
            ' '
        };
        if out.len() + c.len_utf8() > MAX_TEXT - 4 {
            out.push('…');
            break;
        }
        out.push(c);
    }
    out.trim().to_owned()
}

/// Whether the shell takes a row for the login `id` of `vault`.
pub fn usable_id(vault: &str, id: &str) -> bool {
    !id.contains(':') && valid_key(&format!("{vault}:password:{id}"))
}

/// The host of a web address, or nothing.
pub fn host(address: &str) -> &str {
    let rest = address.split_once("://").map_or(address, |(_, rest)| rest);
    let host = rest.split(['/', '?', '#']).next().unwrap_or_default();
    host.rsplit('@').next().unwrap_or_default()
}

enum Message {
    Shell(Event),
    Lock,
    Refresh,
    Settings,
    Stop,
}

pub fn main() -> io::Result<()> {
    program::lift_address_space();
    let ext = Extension::connect(ID)?;
    if !ext.supports(FEATURE_COPY_SECRET) {
        eprintln!("tuna-ext-passwords: this shell can't copy a secret; nothing to do");
    }
    run(ext)
}

fn run(ext: Extension) -> io::Result<()> {
    let able = ext.supports(FEATURE_COPY_SECRET);
    let sender = ext.sender();
    let (tx, rx) = mpsc::channel();
    let events = tx.clone();
    crate::forward_events(ext, move |event| {
        events
            .send(match event {
                Ok(Some(event)) => Message::Shell(event),
                _ => Message::Stop,
            })
            .is_ok()
    });
    let watch = tx.clone();
    std::thread::spawn(move || watch_session(&watch));

    let mut options = Options::read();
    let mut desk = Desk::new(options.vaults());
    let mut used = Instant::now();
    let notify = |id: &str, notice: Notice| {
        sender.send(&Request::Notify {
            title: line(&notice.title),
            body: line(&notice.body),
            icon: ICON.to_owned(),
            id: id.to_owned(),
            actions: notice
                .actions
                .iter()
                .map(|(id, label)| NotifyAction {
                    id: id.clone(),
                    label: label.clone(),
                })
                .collect(),
        })
    };
    let mut held: Option<Message> = None;
    loop {
        let message = match held.take() {
            Some(message) => message,
            None if desk.open() => {
                match rx
                    .recv_timeout((used + options.idle).saturating_duration_since(Instant::now()))
                {
                    Ok(message) => message,
                    Err(RecvTimeoutError::Timeout) => Message::Lock,
                    Err(RecvTimeoutError::Disconnected) => break,
                }
            }
            None => match rx.recv() {
                Ok(message) => message,
                Err(_) => break,
            },
        };
        match message {
            Message::Stop => break,
            Message::Lock => desk.lock(),
            Message::Refresh => desk.refresh(),
            Message::Settings => {
                desk.lock();
                options = Options::read();
                desk = Desk::new(options.vaults());
            }
            Message::Shell(Event::Search { serial, terms }) => {
                // Only the newest search is answered: a first one can take a
                // second, and the user types on.
                if let Ok(next) = rx.try_recv() {
                    let newer = matches!(next, Message::Shell(Event::Search { .. }));
                    held = Some(next);
                    if newer {
                        continue;
                    }
                }
                used = Instant::now();
                let results = if able {
                    desk.search(&terms, &|app| find_app(&[app]).is_some())
                } else {
                    Vec::new()
                };
                sender.send(&Request::SearchResults { serial, results })?;
            }
            Message::Shell(
                Event::ActivateResult { id } | Event::NotificationAction { action: id, .. },
            ) => {
                let chosen = Instant::now();
                let unlocking = id.ends_with(":unlock");
                let done = desk.choose(&id, &prompt::Shell, &|apps| {
                    find_app(apps).is_some_and(|app| program::open_app(&app))
                });
                used = Instant::now();
                match done {
                    Done::Nothing => {}
                    Done::Copy { .. } if chosen.elapsed() > TOO_LATE => notify(
                        "copied",
                        Notice {
                            title: "Nothing Was Copied".into(),
                            body: "That took too long. Search again.".into(),
                            actions: Vec::new(),
                        },
                    )?,
                    Done::Copy { mut text, title } => {
                        let text = SecretText(std::mem::take(&mut *text));
                        sender.send(&Request::CopySecret { text })?;
                        notify(
                            "copied",
                            Notice {
                                title,
                                body: "Paste it in the next 30 seconds.".into(),
                                actions: Vec::new(),
                            },
                        )?;
                    }
                    Done::Tell(notice) => notify("vault", notice)?,
                }
                if unlocking && desk.open() {
                    let _ = tx.send(Message::Refresh);
                }
            }
            Message::Shell(_) => {}
        }
    }
    desk.lock();
    Ok(())
}

/// The extension's settings.
struct Options {
    idle: Duration,
    vaults: [bool; 2],
}

impl Options {
    fn read() -> Self {
        let settings = crate::settings(SCHEMA);
        let on = |key: &str| settings.as_ref().is_none_or(|s| s.boolean(key));
        let minutes = settings.as_ref().map_or(10, |s| s.int(LOCK_MINUTES));
        Self {
            idle: Duration::from_secs(u64::try_from(minutes.clamp(1, 60)).unwrap_or(10) * 60),
            vaults: [on(bitwarden::KEY), on(onepassword::KEY)],
        }
    }

    fn vaults(&self) -> Vec<Box<dyn Vault>> {
        let mut vaults: Vec<Box<dyn Vault>> = Vec::new();
        if self.vaults[0] {
            vaults.push(Box::new(bitwarden::Bitwarden::new()));
        }
        if self.vaults[1] {
            vaults.push(Box::new(onepassword::OnePassword::new()));
        }
        vaults
    }
}

/// Report when the screen locks, the computer goes to sleep or a setting
/// changes. Runs until the process ends.
fn watch_session(tx: &mpsc::Sender<Message>) {
    let context = glib::MainContext::new();
    let _ = context.with_thread_default(|| {
        let bus = |kind| gio::bus_get_sync(kind, gio::Cancellable::NONE).ok();
        let (session, system) = (bus(gio::BusType::Session), bus(gio::BusType::System));
        if session.is_none() {
            eprintln!("tuna-ext-passwords: no session bus: the vaults lock only when unused");
        }
        let locks = [
            session.as_ref().map(|bus| lock_on(bus, &SCREEN_LOCKS, tx)),
            system.as_ref().map(|bus| lock_on(bus, &SLEEPS, tx)),
        ];
        let settings = crate::settings(SCHEMA);
        if let Some(settings) = &settings {
            for key in [LOCK_MINUTES, bitwarden::KEY, onepassword::KEY] {
                let tx = tx.clone();
                crate::watch_setting(settings, key, move || {
                    let _ = tx.send(Message::Settings);
                });
            }
        }
        glib::MainLoop::new(Some(&context), false).run();
        drop((locks, settings));
    });
}

/// A signal whose first value is true when the vaults must lock: its
/// sender, path, interface and name.
type LockSignal = [&'static str; 4];
const SCREEN_LOCKS: LockSignal = [
    "org.gnome.ScreenSaver",
    "/org/gnome/ScreenSaver",
    "org.gnome.ScreenSaver",
    "ActiveChanged",
];
const SLEEPS: LockSignal = [
    "org.freedesktop.login1",
    "/org/freedesktop/login1",
    "org.freedesktop.login1.Manager",
    "PrepareForSleep",
];

fn lock_on(
    bus: &gio::DBusConnection,
    [sender, path, interface, name]: &LockSignal,
    tx: &mpsc::Sender<Message>,
) -> gio::SignalSubscription {
    let tx = tx.clone();
    bus.subscribe_to_signal(
        Some(sender),
        Some(interface),
        Some(name),
        Some(path),
        None,
        gio::DBusSignalFlags::NONE,
        move |signal| {
            if signal.parameters.try_child_get::<bool>(0) == Ok(Some(true)) {
                let _ = tx.send(Message::Lock);
            }
        },
    )
}

fn find_app(ids: &[&str]) -> Option<gio::AppInfo> {
    let all = gio::AppInfo::all();
    ids.iter().find_map(|id| {
        all.iter()
            .find(|app| app.id().is_some_and(|found| found == *id))
            .cloned()
    })
}

#[cfg(test)]
mod tests;
