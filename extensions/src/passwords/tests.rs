use std::cell::RefCell;
use std::io::{BufRead, BufReader};
use std::os::unix::fs::PermissionsExt;
use std::rc::Rc;
use std::sync::Mutex;

use tuna_shell_agents::keyring_prompter::{Event as Act, Prompter, Surface, View, BUS_NAME};

use super::prompt::{Answer, Question, Typed};
use super::*;

/// A vault in memory; the log says what was asked of it.
struct Fake {
    key: &'static str,
    state: State,
    logins: Vec<Login>,
    log: Rc<RefCell<Vec<String>>>,
}

fn login(id: &str, name: &str, user: &str, host: &str, code: Option<bool>) -> Login {
    Login {
        id: id.into(),
        name: name.into(),
        user: user.into(),
        hosts: host.into(),
        code,
        ..Login::default()
    }
}

impl Fake {
    fn new(key: &'static str, state: State) -> Self {
        Self {
            key,
            state,
            logins: Vec::new(),
            log: Rc::default(),
        }
    }

    fn with_logins(mut self) -> Self {
        self.logins = vec![
            login("1", "GitHub", "octocat", "github.com", Some(true)),
            login("2", "My GitLab", "sam", "gitlab.com", Some(false)),
            login("3", "Work", "", "git.example.org", None),
        ];
        self
    }
}

impl Vault for Fake {
    fn key(&self) -> &'static str {
        self.key
    }
    fn name(&self) -> &'static str {
        if self.key == "b" {
            "Bitwarden"
        } else {
            "1Password"
        }
    }
    fn state(&mut self) -> State {
        self.state
    }
    fn unlock(&mut self, ask: &dyn Ask) -> Result<(), Trouble> {
        let question = Question {
            message: "",
            description: "",
            button: "",
        };
        let right = ask.password(&question, &mut |typed| {
            if typed == "right" {
                Answer::Right
            } else {
                Answer::Wrong("no")
            }
        });
        if !right {
            return Err(Trouble::Cancelled);
        }
        self.state = State::Unlocked;
        self.logins = Fake::new("b", State::Unlocked).with_logins().logins;
        Ok(())
    }
    fn lock(&mut self) {
        self.log.borrow_mut().push("lock".into());
        self.state = State::Locked;
        self.logins.clear();
    }
    fn open(&self) -> bool {
        self.state == State::Unlocked
    }
    fn logins(&self) -> &[Login] {
        &self.logins
    }
    fn secret(&mut self, login: &Login, part: Part, _: &dyn Ask) -> Result<Secret, Trouble> {
        self.log
            .borrow_mut()
            .push(format!("{} {}", part.key(), login.id));
        match part {
            Part::Code if login.code.is_none() => Ok(Secret::default()),
            _ => Ok(Zeroizing::new(format!("{}-{}", part.key(), login.id))),
        }
    }
    fn sign_in(&self) -> Option<&'static str> {
        Some("help")
    }
    fn sign_in_subtitle(&self) -> &'static str {
        "s"
    }
    fn unlock_subtitle(&self) -> &'static str {
        "u"
    }
    fn apps(&self) -> &'static [&'static str] {
        &["app.desktop"]
    }
}

fn desk(vaults: Vec<Fake>) -> Desk {
    Desk::new(
        vaults
            .into_iter()
            .map(|v| Box::new(v) as Box<dyn Vault>)
            .collect(),
    )
}

fn rows(desk: &mut Desk, text: &str) -> Vec<(String, String, String)> {
    let terms: Vec<String> = text.split(' ').map(str::to_owned).collect();
    desk.search(&terms, &|_| false)
        .into_iter()
        .map(|r| (r.id, r.label, r.subtitle))
        .collect()
}

fn ids(desk: &mut Desk, text: &str) -> Vec<String> {
    rows(desk, text).into_iter().map(|r| r.0).collect()
}

fn nobody() -> Typed {
    Typed(RefCell::new(Vec::new()))
}

fn choose(desk: &mut Desk, id: &str) -> Done {
    desk.choose(id, &nobody(), &|_| false)
}

#[test]
fn every_word_must_match_and_names_that_start_with_the_first_lead() {
    let mut desk = desk(vec![Fake::new("b", State::Unlocked).with_logins()]);
    assert_eq!(
        ids(&mut desk, "git"),
        ["b:password:1", "b:password:2", "b:password:3"]
    );
    assert_eq!(ids(&mut desk, "git sam"), ["b:password:2"]);
    assert_eq!(ids(&mut desk, "octo"), ["b:password:1"]);
    assert!(rows(&mut desk, "git nobody").is_empty());
    assert!(desk.search(&[], &|_| false).is_empty());
}

#[test]
fn a_last_word_asks_for_the_user_name_or_the_code() {
    let mut desk = desk(vec![Fake::new("b", State::Unlocked).with_logins()]);
    // Without a user name there is none to copy; a code may turn out missing.
    assert_eq!(ids(&mut desk, "git user"), ["b:user:1", "b:user:2"]);
    assert_eq!(ids(&mut desk, "git code"), ["b:code:1", "b:code:3"]);
    assert_eq!(rows(&mut desk, "git code")[0].2, "One-time code · octocat");
    // Alone it is a name like any other.
    assert!(rows(&mut desk, "code").is_empty());
    assert!(
        matches!(choose(&mut desk, "b:code:1"), Done::Copy { text, title }
        if *text == "code-1" && title == "GitHub One-Time Code Copied")
    );
    assert!(matches!(choose(&mut desk, "b:code:3"), Done::Tell(n)
        if n.title == "No One-Time Code for Work"));
}

#[test]
fn a_secret_is_fetched_only_for_the_row_that_was_chosen() {
    let vault = Fake::new("b", State::Unlocked).with_logins();
    let log = vault.log.clone();
    let mut desk = desk(vec![vault]);
    let found = desk.search(&["git".to_owned()], &|_| false);
    assert!(!format!("{found:?}").contains("password-1"));
    assert!(log.borrow().is_empty());
    assert!(
        matches!(choose(&mut desk, "b:password:1"), Done::Copy { text, .. }
        if *text == "password-1")
    );
    assert_eq!(*log.borrow(), ["password 1"]);
    for odd in [
        "",
        "b",
        "x:password:1",
        "b:other:1",
        "b:unlock:1",
        "b:password",
    ] {
        assert_eq!(choose(&mut desk, odd), Done::Nothing, "{odd}");
    }
}

#[test]
fn a_closed_vault_shows_one_row_and_offers_what_was_wanted_once_open() {
    let mut desk = desk(vec![
        Fake::new("b", State::Locked),
        Fake::new("o", State::Missing),
    ]);
    assert_eq!(ids(&mut desk, "git"), ["b:unlock"]);
    assert_eq!(choose(&mut desk, "b:unlock"), Done::Nothing, "cancelled");
    assert!(!desk.open());
    let typed = Typed(RefCell::new(vec!["wrong", "right"]));
    let Done::Tell(notice) = desk.choose("b:unlock", &typed, &|_| false) else {
        panic!("no notice");
    };
    assert_eq!(notice.title, "Bitwarden Is Unlocked");
    assert_eq!(notice.actions[0], ("b:password:1".into(), "GitHub".into()));
    assert_eq!(notice.actions.len(), 3);
    assert!(desk.open());
    // And it can be locked from the search.
    assert_eq!(ids(&mut desk, "lock"), ["b:lock"]);
    choose(&mut desk, "b:lock");
    assert!(!desk.open());
}

#[test]
fn two_vaults_share_the_list_and_a_closed_one_keeps_its_row() {
    let mut desk = desk(vec![
        Fake::new("b", State::Unlocked).with_logins(),
        Fake::new("o", State::Unlocked).with_logins(),
    ]);
    let found = rows(&mut desk, "git");
    assert_eq!(found.len(), 5);
    assert_eq!(found[0].2, "octocat · Bitwarden");
    assert_eq!(found[1].2, "octocat · 1Password");

    let mut many = Fake::new("b", State::Unlocked);
    many.logins = (0..9)
        .map(|n| login(&n.to_string(), &format!("git{n}"), "", "", None))
        .collect();
    let mut desk = self::desk(vec![many, Fake::new("o", State::Locked)]);
    let found = ids(&mut desk, "git");
    assert_eq!((found.len(), found[4].as_str()), (5, "o:unlock"));
}

#[test]
fn locking_forgets_every_login() {
    let vault = Fake::new("b", State::Unlocked).with_logins();
    let log = vault.log.clone();
    let mut desk = desk(vec![vault]);
    desk.lock();
    assert_eq!(*log.borrow(), ["lock"]);
    assert_eq!(ids(&mut desk, "git"), ["b:unlock"]);
    assert!(matches!(choose(&mut desk, "b:password:1"), Done::Tell(n)
        if n.title == "Bitwarden Is Locked"));
}

#[test]
fn the_managers_app_opens_by_its_name() {
    let mut desk = desk(vec![Fake::new("b", State::Locked)]);
    let terms = ["bitw".to_owned()];
    let found = desk.search(&terms, &|app| app == "app.desktop");
    assert_eq!(found[1].id, "b:open");
    let opened = RefCell::new(Vec::new());
    let done = desk.choose("b:open", &nobody(), &|apps| {
        opened
            .borrow_mut()
            .extend(apps.iter().map(|a| (*a).to_owned()));
        true
    });
    assert_eq!(done, Done::Nothing);
    assert_eq!(*opened.borrow(), ["app.desktop"]);
}

#[test]
fn text_from_a_vault_is_one_bounded_line() {
    assert_eq!(line("  a\nb\u{202e}c "), "a b c");
    let long = line(&"é".repeat(400));
    assert!(valid_text(&long, MAX_TEXT, false) && long.ends_with('…'));
    assert!(usable_id("onepassword", "abcdefghijklmnopqrstuvwxyz"));
    assert!(!usable_id("b", "a b") && !usable_id("b", "a:b"));
    assert_eq!(host("https://me:x@example.org/a?b"), "example.org");
    assert_eq!(host("example.org"), "example.org");
}

/// A stand-in `bw` or `op` from `tests/fixtures`, in a directory of its own.
fn stand_in(name: &'static str) -> Option<Vec<String>> {
    static DIR: Mutex<Option<tempfile::TempDir>> = Mutex::new(None);
    let mut dir = DIR.lock().unwrap();
    let dir = dir.get_or_insert_with(|| tempfile::tempdir().unwrap());
    let file = dir.path().join(name);
    if !file.exists() {
        let fixture = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("tests/fixtures/passwords")
            .join(name);
        std::fs::copy(fixture, &file).unwrap();
        std::fs::set_permissions(&file, std::fs::Permissions::from_mode(0o755)).unwrap();
    }
    // Through the shell: a file just written may be busy for a moment.
    Some(vec!["/bin/sh".into(), file.to_string_lossy().into_owned()])
}

#[test]
fn bitwarden_unlocks_lists_copies_and_locks() {
    let mut vault = bitwarden::Bitwarden::with(|| stand_in("bw"));
    assert_eq!(vault.state(), State::Locked);
    assert_eq!(vault.unlock(&nobody()), Err(Trouble::Cancelled));
    assert!(!vault.open());
    let typed = Typed(RefCell::new(vec!["wrong", "correct horse"]));
    assert_eq!(vault.unlock(&typed), Ok(()));
    assert_eq!(vault.state(), State::Unlocked);
    let [github, bank] = vault.logins() else {
        panic!("{:?}", vault.logins());
    };
    let (github, bank) = (github.clone(), bank.clone());
    assert_eq!(github.name, "GitHub");
    let get = |vault: &mut bitwarden::Bitwarden, login: &Login, part, typed| {
        vault
            .secret(login, part, &Typed(RefCell::new(typed)))
            .map(|s| s.to_string())
    };
    assert_eq!(
        get(&mut vault, &github, Part::Password, vec![]),
        Ok("hunter,\"2".into())
    );
    assert_eq!(
        get(&mut vault, &github, Part::Code, vec![]),
        Ok("123456".into())
    );
    assert_eq!(
        get(&mut vault, &github, Part::User, vec![]),
        Ok("octocat".into())
    );
    // Marked "master password re-prompt": only with the password again.
    assert_eq!(
        get(&mut vault, &bank, Part::Password, vec![]),
        Err(Trouble::Cancelled)
    );
    assert_eq!(
        get(&mut vault, &bank, Part::Password, vec!["correct horse"]),
        Ok("vault door".into())
    );
    vault.lock();
    assert!(!vault.open() && vault.logins().is_empty());
    assert_eq!(vault.state(), State::Locked);
    assert_eq!(
        get(&mut vault, &github, Part::Password, vec![]),
        Err(Trouble::Locked)
    );
}

#[test]
fn onepassword_asks_through_its_own_app() {
    let mut vault = onepassword::OnePassword::with(|| stand_in("op"));
    assert_eq!(vault.state(), State::Locked);
    assert_eq!(vault.unlock(&nobody()), Ok(()));
    let login = vault.logins()[0].clone();
    assert_eq!((&*login.name, &*login.user), ("GitHub", "octocat"));
    for (part, text) in [
        (Part::Password, "hunter,\"2"),
        (Part::User, "octocat"),
        (Part::Code, "123456"),
    ] {
        assert_eq!(*vault.secret(&login, part, &nobody()).unwrap(), text);
    }
    vault.lock();
    assert!(vault.logins().is_empty());
    let mut none = onepassword::OnePassword::with(|| None);
    assert_eq!(none.state(), State::Missing);
}

/// Types the next of `typed` into each dialog; `None` is Cancel.
struct Typist {
    act: Rc<dyn Fn(Act)>,
    typed: RefCell<std::vec::IntoIter<Option<&'static str>>>,
    seen: mpsc::Sender<(String, String)>,
}

impl Surface for Typist {
    fn show(&self, view: &View) {
        let (message, warning) = (&view.props.message, &view.props.warning);
        let _ = self.seen.send((message.clone(), warning.clone()));
        let typed = self.typed.borrow_mut().next().flatten();
        let act = self.act.clone();
        glib::MainContext::ref_thread_default().spawn_local(async move {
            act(match typed {
                Some(typed) => Act::Password {
                    secret: tuna_shell_agents::Secret::new(typed.to_owned()),
                    choice: false,
                },
                None => Act::Cancel,
            });
        });
    }
    fn close(&self) {}
}

fn connect(address: &str) -> gio::DBusConnection {
    let flags = gio::DBusConnectionFlags::AUTHENTICATION_CLIENT
        | gio::DBusConnectionFlags::MESSAGE_BUS_CONNECTION;
    gio::DBusConnection::for_address_sync(address, flags, None, gio::Cancellable::NONE).unwrap()
}

/// A bus that ends with the test.
struct Daemon(std::process::Child);

impl Drop for Daemon {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

fn private_bus() -> (Daemon, String) {
    let mut daemon = std::process::Command::new("dbus-daemon")
        .args(["--session", "--nofork", "--print-address=1"])
        .stdout(std::process::Stdio::piped())
        .spawn()
        .expect("dbus-daemon starts");
    let mut address = String::new();
    BufReader::new(daemon.stdout.take().unwrap())
        .read_line(&mut address)
        .unwrap();
    (Daemon(daemon), address.trim().to_owned())
}

/// Both signals end an open vault; the one that says the screen is back, and
/// one from a stranger, do not.
#[test]
fn the_vaults_lock_with_the_screen_and_before_sleep() {
    for signal in [&SCREEN_LOCKS, &SLEEPS] {
        let (_daemon, address) = private_bus();
        let (bus, shell) = (connect(&address), connect(&address));
        let (tx, rx) = mpsc::channel();
        let context = glib::MainContext::new();
        context
            .with_thread_default(|| {
                let _watch = lock_on(&bus, signal, &tx);
                let [sender, path, interface, name] = *signal;
                let say = |on: bool| {
                    shell
                        .emit_signal(None, path, interface, name, Some(&(on,).to_variant()))
                        .unwrap();
                    shell.flush_sync(gio::Cancellable::NONE).unwrap();
                };
                let locks = || {
                    let end = Instant::now() + Duration::from_millis(300);
                    while Instant::now() < end {
                        if !context.iteration(false) {
                            std::thread::sleep(Duration::from_millis(5));
                        }
                    }
                    rx.try_iter().filter(|m| matches!(m, Message::Lock)).count()
                };
                say(true);
                assert_eq!(locks(), 0, "{name} from a stranger");
                let (at, asks) = ("/org/freedesktop/DBus", "org.freedesktop.DBus");
                shell
                    .call_sync(
                        Some(asks),
                        at,
                        asks,
                        "RequestName",
                        Some(&(sender, 0u32).to_variant()),
                        None,
                        gio::DBusCallFlags::NONE,
                        5000,
                        gio::Cancellable::NONE,
                    )
                    .unwrap();
                locks();
                say(false);
                assert_eq!(locks(), 0, "{name} false");
                say(true);
                assert_eq!(locks(), 1, "{name}");
            })
            .unwrap();
    }
}

/// The question against the shell's real prompter, on a bus of its own. What
/// the dialogs said: their message and their warning.
fn on_the_shells_dialog(
    typed: Vec<Option<&'static str>>,
    check: &mut dyn FnMut(&str) -> Answer,
) -> (bool, Vec<(String, String)>) {
    let (_daemon, address) = private_bus();
    let (seen, warnings) = mpsc::channel();
    let context = glib::MainContext::new();
    let main = glib::MainLoop::new(Some(&context), false);
    let (quit, theirs) = (main.clone(), address.clone());
    let shell = std::thread::spawn(move || {
        context
            .with_thread_default(|| {
                let typed = RefCell::new(typed);
                let prompter = Prompter::new(Box::new(move |act| {
                    Rc::new(Typist {
                        act,
                        typed: RefCell::new(typed.take().into_iter()),
                        seen: seen.clone(),
                    })
                }));
                prompter.own(&connect(&theirs));
                prompter.sync_lock(Some(false));
                main.run();
            })
            .unwrap();
    });
    let bus = connect(&address);
    let owned = || {
        let asked = (BUS_NAME,).to_variant();
        let (name, path) = ("org.freedesktop.DBus", "/org/freedesktop/DBus");
        bus.call_sync(
            Some(name),
            path,
            name,
            "NameHasOwner",
            Some(&asked),
            None,
            gio::DBusCallFlags::NONE,
            5000,
            gio::Cancellable::NONE,
        )
        .unwrap()
        .get::<(bool,)>()
        .unwrap()
        .0
    };
    let end = Instant::now() + Duration::from_secs(10);
    while !owned() {
        assert!(Instant::now() < end, "no prompter");
        std::thread::sleep(Duration::from_millis(10));
    }
    let question = Question {
        message: "Unlock Bitwarden",
        description: "Enter the master password.",
        button: "Unlock",
    };
    let right = prompt::ask(&bus, &question, check);
    quit.quit();
    shell.join().unwrap();
    (right.unwrap(), warnings.try_iter().collect())
}

#[test]
fn the_shells_dialog_asks_until_the_password_is_right() {
    let mut tried = Vec::new();
    let (right, seen) = on_the_shells_dialog(vec![Some("wröng"), Some("right")], &mut |typed| {
        tried.push(typed.to_owned());
        if typed == "right" {
            Answer::Right
        } else {
            Answer::Wrong("Try again.")
        }
    });
    assert!(right);
    assert_eq!(tried, ["wröng", "right"]);
    assert_eq!(seen[0], ("Unlock Bitwarden".into(), String::new()));
    assert_eq!(seen[1].1, "Try again.");
}

#[test]
fn a_cancelled_dialog_checks_nothing() {
    let (right, seen) = on_the_shells_dialog(vec![None], &mut |_| unreachable!());
    assert!(!right);
    assert_eq!(seen.len(), 1);
}
