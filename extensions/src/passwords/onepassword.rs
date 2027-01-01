//! 1Password through its own command-line program, `op`, which asks the
//! desktop app (<https://developer.1password.com/docs/cli/app-integration/>).
//!
//! The app does the unlocking: it shows its own window, or asks for the
//! fingerprint or the account's password, and remembers the answer for ten
//! minutes of use. So no password of 1Password's passes through here. Its
//! Flatpak and Snap can't talk to `op`.

use std::time::{Duration, Instant};

use serde::Deserialize;
use zeroize::{Zeroize, Zeroizing};

use super::prompt::Ask;
use super::{host, line, program, usable_id, Login, Part, Secret, State, Trouble, Vault};

pub const KEY: &str = "onepassword";
/// The user answers 1Password's question within this.
const ANSWER: Duration = Duration::from_secs(120);
const QUICK: Duration = Duration::from_secs(20);
const RECHECK: Duration = Duration::from_secs(5);
const SET_UP: &str = "In 1Password, open Settings, then Developer, and turn on \
                      “Integrate with 1Password CLI”. Then search again.";

pub struct OnePassword {
    accounts: Vec<String>,
    logins: Vec<Login>,
    checked: Option<(Instant, State)>,
    open: bool,
    find: fn() -> Option<Vec<String>>,
}

fn command() -> Option<Vec<String>> {
    Some(vec![program::find("op")?.to_string_lossy().into_owned()])
}

#[derive(Deserialize)]
struct Account {
    account_uuid: String,
}

#[derive(Deserialize)]
struct Item {
    id: String,
    title: Option<String>,
    additional_information: Option<String>,
    urls: Option<Vec<Url>>,
}

#[derive(Deserialize)]
struct Url {
    href: Option<String>,
}

#[derive(Deserialize)]
struct Details {
    #[serde(default)]
    fields: Vec<Field>,
}

#[derive(Deserialize)]
struct Field {
    #[serde(default)]
    r#type: String,
    #[serde(default)]
    purpose: String,
    value: Option<String>,
    totp: Option<String>,
}

impl Drop for Field {
    fn drop(&mut self) {
        self.value.zeroize();
        self.totp.zeroize();
    }
}

fn accounts(list: &[u8]) -> Vec<String> {
    let list: Vec<Account> = serde_json::from_slice(list).unwrap_or_default();
    list.into_iter()
        .map(|account| account.account_uuid)
        .collect()
}

fn logins(list: &[u8], account: &str) -> Option<Vec<Login>> {
    let items: Vec<Item> = serde_json::from_slice(list).ok()?;
    let login = |item: Item| {
        let hosts: Vec<String> = item
            .urls
            .unwrap_or_default()
            .iter()
            .filter_map(|url| Some(host(url.href.as_deref()?).to_owned()))
            .collect();
        let name = line(&item.title.unwrap_or_default());
        // 1Password writes a dash for a login without a user name.
        let user = item.additional_information.filter(|user| user != "—");
        (usable_id(KEY, &item.id) && !name.is_empty()).then(|| Login {
            id: item.id,
            name,
            user: line(&user.unwrap_or_default()),
            hosts: hosts.join("\n"),
            code: None,
            ask_again: false,
            place: account.to_owned(),
        })
    };
    Some(items.into_iter().filter_map(login).collect())
}

/// The part of an item's details that was asked for; empty without one.
fn part(details: &[u8], part: Part) -> Option<Secret> {
    let mut details: Details = serde_json::from_slice(details).ok()?;
    let field = details.fields.iter_mut().find(|field| match part {
        Part::Password => field.purpose == "PASSWORD",
        Part::User => field.purpose == "USERNAME",
        Part::Code => field.r#type == "OTP",
    });
    let text = field.and_then(|field| match part {
        Part::Code => field.totp.take(),
        _ => field.value.take(),
    });
    Some(Zeroizing::new(text.unwrap_or_default()))
}

impl Default for OnePassword {
    fn default() -> Self {
        Self::new()
    }
}

impl OnePassword {
    pub fn new() -> Self {
        Self::with(command)
    }

    /// With another way to start `op`, for tests.
    pub fn with(find: fn() -> Option<Vec<String>>) -> Self {
        Self {
            accounts: Vec::new(),
            logins: Vec::new(),
            checked: None,
            open: false,
            find,
        }
    }

    fn run(&self, args: &[&str], wait: Duration) -> Option<program::Output> {
        let app = [
            ("OP_BIOMETRIC_UNLOCK_ENABLED", "true"),
            ("OP_FORMAT", "json"),
        ];
        program::run(&(self.find)()?, args, &app, wait)
    }
}

/// What to tell the user of a failure.
fn trouble(out: Option<program::Output>) -> Trouble {
    let Some(out) = out else {
        return Trouble::failed("1Password didn’t answer in time.");
    };
    let error = out.error.to_lowercase();
    if error.contains("dismissed") || error.contains("cancel") || error.contains("denied") {
        return Trouble::Cancelled;
    }
    eprintln!(
        "tuna-ext-passwords: op: {}",
        out.error.lines().next().unwrap_or_default()
    );
    if error.contains("connect") {
        return Trouble::failed("Open 1Password and search again.");
    }
    Trouble::failed("1Password didn’t give it.")
}

impl Vault for OnePassword {
    fn key(&self) -> &'static str {
        KEY
    }

    fn name(&self) -> &'static str {
        "1Password"
    }

    fn state(&mut self) -> State {
        if self.open {
            return State::Unlocked;
        }
        if let Some((_, state)) = self.checked.filter(|(at, _)| at.elapsed() < RECHECK) {
            return state;
        }
        let state = if (self.find)().is_none() {
            State::Missing
        } else {
            // This asks the user nothing.
            self.accounts = self
                .run(&["account", "list"], QUICK)
                .filter(|out| out.success)
                .map(|out| accounts(&out.stdout))
                .unwrap_or_default();
            if self.accounts.is_empty() {
                State::SignedOut
            } else {
                State::Locked
            }
        };
        self.checked = Some((Instant::now(), state));
        state
    }

    fn unlock(&mut self, _: &dyn Ask) -> Result<(), Trouble> {
        let mut all = Vec::new();
        for account in &self.accounts {
            let args = [
                "item",
                "list",
                "--categories",
                "Login",
                "--account",
                account,
            ];
            let out = self.run(&args, ANSWER);
            let list = out
                .as_ref()
                .filter(|out| out.success)
                .and_then(|out| logins(&out.stdout, account));
            all.extend(list.ok_or_else(|| trouble(out))?);
        }
        self.logins = all;
        self.open = true;
        Ok(())
    }

    /// Forgets the logins. 1Password itself locks by its own settings: with
    /// the screen, and when it is unused.
    fn lock(&mut self) {
        self.open = false;
        self.logins.clear();
        self.checked = None;
    }

    fn open(&self) -> bool {
        self.open
    }

    fn logins(&self) -> &[Login] {
        &self.logins
    }

    fn secret(&mut self, login: &Login, wanted: Part, _: &dyn Ask) -> Result<Secret, Trouble> {
        if wanted == Part::User && !login.user.is_empty() {
            return Ok(Zeroizing::new(login.user.clone()));
        }
        // As JSON: the plain output quotes a password that has a comma.
        let out = self.run(
            &["item", "get", &login.id, "--account", &login.place],
            ANSWER,
        );
        out.as_ref()
            .filter(|out| out.success)
            .and_then(|out| part(&out.stdout, wanted))
            .ok_or_else(|| trouble(out))
    }

    fn sign_in(&self) -> Option<&'static str> {
        Some(SET_UP)
    }

    fn sign_in_subtitle(&self) -> &'static str {
        "Needs a switch in 1Password’s settings"
    }

    fn unlock_subtitle(&self) -> &'static str {
        "1Password asks you"
    }

    fn apps(&self) -> &'static [&'static str] {
        &["1password.desktop", "com.onepassword.OnePassword.desktop"]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_list_becomes_logins() {
        let list = br#"[
            {"id":"abc","title":"GitHub","version":1,"vault":{"id":"v","name":"Private"},
             "category":"LOGIN","additional_information":"octocat",
             "urls":[{"label":"website","primary":true,"href":"https://github.com"}]},
            {"id":"def","title":"Router","additional_information":"\u2014"}
        ]"#;
        let found = logins(list, "ACC").unwrap();
        assert_eq!(found[0].user, "octocat");
        assert_eq!(found[0].hosts, "github.com");
        assert_eq!((&*found[0].place, found[0].code), ("ACC", None));
        assert_eq!(found[1].user, "");
        assert_eq!(
            accounts(br#"[{"url":"my.1password.com","account_uuid":"ACC"}]"#),
            ["ACC"]
        );
        assert!(accounts(b"").is_empty());
    }

    #[test]
    fn details_give_only_the_part_asked_for() {
        let details = br#"{"id":"abc","fields":[
            {"id":"username","type":"STRING","purpose":"USERNAME","label":"username","value":"octocat"},
            {"id":"password","type":"CONCEALED","purpose":"PASSWORD","label":"Passwort","value":"a,\"b"},
            {"id":"TOTP_1","type":"OTP","label":"one-time password","value":"otpauth://totp/x","totp":"123456"}]}"#;
        assert_eq!(*part(details, Part::Password).unwrap(), "a,\"b");
        assert_eq!(*part(details, Part::User).unwrap(), "octocat");
        assert_eq!(*part(details, Part::Code).unwrap(), "123456");
        assert_eq!(*part(b"{\"fields\":[]}", Part::Code).unwrap(), "");
        assert!(part(b"[ERROR] no", Part::Password).is_none());
    }

    #[test]
    fn a_dismissed_question_is_no_error() {
        let failed = |error: &str| {
            trouble(Some(program::Output {
                success: false,
                stdout: Zeroizing::default(),
                error: error.to_owned(),
            }))
        };
        assert_eq!(
            failed("[ERROR] authorization prompt dismissed, please try again"),
            Trouble::Cancelled
        );
        assert!(matches!(
            failed("[ERROR] connecting to desktop app: read: connection reset"),
            Trouble::Failed(why) if why.contains("Open 1Password")
        ));
        assert!(matches!(trouble(None), Trouble::Failed(_)));
    }
}
