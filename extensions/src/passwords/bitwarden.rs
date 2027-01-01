//! Bitwarden through its own command-line program, `bw`
//! (<https://bitwarden.com/help/cli/>), installed by itself or in the desktop
//! app's Flatpak.
//!
//! `bw unlock` takes the master password and answers a session key. The key
//! is kept in memory only, and without it the vault on disk is as good as
//! locked. `bw serve` is not used: any program could ask it for passwords.
//!
//! `bw` has one session at a time, shared with the user's terminal: unlocking
//! here ends one made there, and the other way around.

use std::time::{Duration, Instant};

use serde::de::IgnoredAny;
use serde::Deserialize;
use zeroize::Zeroizing;

use super::prompt::{Answer, Ask, Question};
use super::{host, line, program, usable_id, Login, Part, Secret, State, Trouble, Vault};

pub const KEY: &str = "bitwarden";
const FLATPAK: &str = "com.bitwarden.desktop";
/// Local work, with a slow disk in mind.
const QUICK: Duration = Duration::from_secs(20);
/// Work that may ask the server.
const SLOW: Duration = Duration::from_secs(60);
/// How long the state of a closed vault is taken for granted.
const RECHECK: Duration = Duration::from_secs(5);

pub struct Bitwarden {
    session: Option<Zeroizing<String>>,
    logins: Vec<Login>,
    checked: Option<(Instant, State)>,
    account: String,
    find: fn() -> Option<Vec<String>>,
}

/// How to start `bw`.
fn command() -> Option<Vec<String>> {
    if let Some(bw) = program::find("bw") {
        return Some(vec![bw.to_string_lossy().into_owned()]);
    }
    let flatpak = program::find("flatpak")?;
    program::has_flatpak(FLATPAK).then(|| {
        vec![
            flatpak.to_string_lossy().into_owned(),
            "run".into(),
            "--command=bw".into(),
            FLATPAK.into(),
        ]
    })
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Status {
    status: String,
    user_email: Option<String>,
}

#[derive(Deserialize)]
struct Item {
    id: String,
    name: Option<String>,
    #[serde(default)]
    reprompt: u8,
    login: Option<ItemLogin>,
}

#[derive(Deserialize)]
struct ItemLogin {
    username: Option<String>,
    // Passwords are in the list too: they are skipped, not kept.
    totp: Option<IgnoredAny>,
    uris: Option<Vec<Uri>>,
}

#[derive(Deserialize)]
struct Uri {
    uri: Option<String>,
}

fn parse(list: &[u8]) -> Option<Vec<Login>> {
    let items: Vec<Item> = serde_json::from_slice(list).ok()?;
    let login = |item: Item| {
        let login = item.login?;
        let hosts: Vec<String> = login
            .uris
            .unwrap_or_default()
            .iter()
            .filter_map(|uri| Some(host(uri.uri.as_deref()?).to_owned()))
            .collect();
        let name = line(&item.name.unwrap_or_default());
        (usable_id(KEY, &item.id) && !name.is_empty()).then(|| Login {
            id: item.id,
            name,
            user: line(&login.username.unwrap_or_default()),
            hosts: hosts.join("\n"),
            code: Some(login.totp.is_some()),
            ask_again: item.reprompt != 0,
            place: String::new(),
        })
    };
    Some(items.into_iter().filter_map(login).collect())
}

impl Default for Bitwarden {
    fn default() -> Self {
        Self::new()
    }
}

impl Bitwarden {
    pub fn new() -> Self {
        Self::with(command)
    }

    /// With another way to start `bw`, for tests.
    pub fn with(find: fn() -> Option<Vec<String>>) -> Self {
        Self {
            session: None,
            logins: Vec::new(),
            checked: None,
            account: String::new(),
            find,
        }
    }

    fn run(&self, args: &[&str], more: &[(&str, &str)], wait: Duration) -> Option<program::Output> {
        let mut secrets = vec![("BW_NOINTERACTION", "true")];
        secrets.extend_from_slice(more);
        if let Some(session) = &self.session {
            secrets.push(("BW_SESSION", session));
        }
        program::run(&(self.find)()?, args, &secrets, wait)
    }

    fn forget(&mut self) {
        self.session = None;
        self.logins.clear();
        self.checked = None;
    }

    /// Ask for the master password until it is right, and keep the new
    /// session's key.
    fn open(&mut self, message: &str, button: &str, ask: &dyn Ask) -> Result<(), Trouble> {
        let account = self.account.clone();
        let mut failure = None;
        let question = Question {
            message,
            description: &if account.is_empty() {
                "Enter your master password.".to_owned()
            } else {
                format!("Enter the master password of {account}.")
            },
            button,
        };
        let answered = ask.password(&question, &mut |password| {
            let out = self.run(
                &["unlock", "--raw", "--passwordenv", "TUNA_BW_PASSWORD"],
                &[("TUNA_BW_PASSWORD", password)],
                SLOW,
            );
            let Some(out) = out else {
                failure = Some(Trouble::failed("Bitwarden’s program didn’t answer."));
                return Answer::GiveUp;
            };
            let key = out.text();
            if out.success && !key.is_empty() {
                self.session = Some(key);
                return Answer::Right;
            }
            // Offline, a wrong password is a failed decryption.
            if out.error.contains("ecryption") || out.error.contains("nvalid master password") {
                return Answer::Wrong("That isn’t the master password. Try again.");
            }
            eprintln!("tuna-ext-passwords: bw unlock: {}", last_line(&out.error));
            failure = Some(Trouble::failed("Bitwarden’s program couldn’t unlock it."));
            Answer::GiveUp
        });
        match (failure, answered) {
            (Some(trouble), _) => Err(trouble),
            (None, true) => Ok(()),
            (None, false) => Err(Trouble::Cancelled),
        }
    }

    fn read(&mut self) -> Result<(), Trouble> {
        let list = self
            .run(&["list", "items"], &[], SLOW)
            .filter(|out| out.success)
            .and_then(|out| parse(&out.stdout))
            .ok_or_else(|| Trouble::failed("Bitwarden’s program didn’t list your logins."))?;
        self.logins = list;
        Ok(())
    }
}

/// An error's last line, for the journal: the ones before can be a trace.
fn last_line(error: &str) -> &str {
    error
        .lines()
        .rev()
        .find(|l| !l.trim().is_empty())
        .unwrap_or("no reason given")
}

impl Vault for Bitwarden {
    fn key(&self) -> &'static str {
        KEY
    }

    fn name(&self) -> &'static str {
        "Bitwarden"
    }

    fn state(&mut self) -> State {
        if self.session.is_some() {
            return State::Unlocked;
        }
        if let Some((_, state)) = self.checked.filter(|(at, _)| at.elapsed() < RECHECK) {
            return state;
        }
        let state = if (self.find)().is_none() {
            State::Missing
        } else {
            let status = self
                .run(&["status"], &[], QUICK)
                .and_then(|out| serde_json::from_slice::<Status>(&out.stdout).ok());
            match status {
                Some(status) if status.status == "unauthenticated" => State::SignedOut,
                Some(status) => {
                    self.account = line(&status.user_email.unwrap_or_default());
                    State::Locked
                }
                None => State::Missing,
            }
        };
        self.checked = Some((Instant::now(), state));
        state
    }

    fn unlock(&mut self, ask: &dyn Ask) -> Result<(), Trouble> {
        self.open("Unlock Bitwarden", "Unlock", ask)?;
        self.read().inspect_err(|_| self.forget())
    }

    fn refresh(&mut self) {
        if self.session.is_some()
            && self
                .run(&["sync"], &[], SLOW)
                .is_some_and(|out| out.success)
            && self.read().is_err()
        {
            self.forget();
        }
    }

    fn lock(&mut self) {
        if self.session.is_some() {
            // Forgotten first: that alone closes the vault to us.
            self.forget();
            let _ = self.run(&["lock"], &[], QUICK);
        }
    }

    fn open(&self) -> bool {
        self.session.is_some()
    }

    fn logins(&self) -> &[Login] {
        &self.logins
    }

    fn secret(&mut self, login: &Login, part: Part, ask: &dyn Ask) -> Result<Secret, Trouble> {
        if part == Part::User {
            return Ok(Zeroizing::new(login.user.clone()));
        }
        if login.ask_again {
            // `bw` leaves this mark to whoever calls it.
            self.open(&format!("Copy from {}", login.name), "Copy", ask)?;
        }
        let what = if part == Part::Code {
            "totp"
        } else {
            "password"
        };
        let out = self
            .run(&["get", what, &login.id, "--raw"], &[], SLOW)
            .ok_or_else(|| Trouble::failed("Bitwarden’s program didn’t answer."))?;
        if out.success {
            return Ok(out.text());
        }
        if out.error.contains("locked") || out.text().contains("locked") {
            self.forget();
            return Err(Trouble::Locked);
        }
        eprintln!(
            "tuna-ext-passwords: bw get {what}: {}",
            last_line(&out.error)
        );
        Err(Trouble::failed("Bitwarden didn’t give it."))
    }

    fn sign_in(&self) -> Option<&'static str> {
        let mut command = vec!["xdg-terminal-exec".to_owned()];
        command.extend((self.find)()?);
        command.push("login".into());
        (!program::open(&command)).then_some("Run bw login in a terminal.")
    }

    fn sign_in_subtitle(&self) -> &'static str {
        "Once, in a terminal"
    }

    fn unlock_subtitle(&self) -> &'static str {
        "Asks for your master password"
    }

    fn apps(&self) -> &'static [&'static str] {
        &["com.bitwarden.desktop.desktop", "bitwarden.desktop"]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_list_becomes_logins_without_their_passwords() {
        let list = br#"[
            {"id":"a1","type":1,"name":"GitHub","reprompt":0,"login":{"username":"octocat",
             "password":"hunter2","totp":"JBSW","uris":[{"match":null,"uri":"https://me@github.com/login"}]}},
            {"id":"a2","type":1,"name":"Bank\u202e","reprompt":1,"login":{"username":null,
             "password":"x","totp":null,"uris":null}},
            {"id":"a3","type":2,"name":"A note","secureNote":{"type":0}},
            {"id":"a:4","type":1,"name":"Odd id","login":{}},
            {"id":"a5","type":1,"name":"","login":{}}
        ]"#;
        let logins = parse(list).unwrap();
        assert_eq!(logins.len(), 2);
        assert_eq!(
            logins[0],
            Login {
                id: "a1".into(),
                name: "GitHub".into(),
                user: "octocat".into(),
                hosts: "github.com".into(),
                code: Some(true),
                ..Login::default()
            }
        );
        assert_eq!((&*logins[1].name, logins[1].code), ("Bank", Some(false)));
        assert!(logins[1].ask_again);
        assert!(!format!("{logins:?}").contains("hunter2"));
        assert!(parse(b"Vault is locked.").is_none());
    }
}
