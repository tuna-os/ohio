//! Asking for a master password with the shell's own dialog, the one the
//! keyring uses: `org.gnome.keyring.SystemPrompter`, gcr's protocol
//! (tuna-desktop crates/shell-agents/src/keyring_prompter.rs). The dialog is
//! the shell's, covers the whole screen and is refused while it is locked.
//! The password crosses the bus encrypted.

use std::cell::RefCell;
use std::collections::VecDeque;
use std::rc::Rc;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::Arc;
use std::time::Duration;

use gio::prelude::*;
use tuna_shell_agents::keyring_exchange::Exchange;
use tuna_shell_agents::keyring_prompter::{BUS_NAME, CALLBACK_IFACE, OBJECT_PATH, PROMPTER_IFACE};
#[cfg(test)]
use zeroize::Zeroizing;

const XML: &str = r#"<node>
  <interface name="org.gnome.keyring.internal.Prompter.Callback">
    <method name="PromptReady">
      <arg name="reply" type="s" direction="in"/>
      <arg name="properties" type="a{sv}" direction="in"/>
      <arg name="exchange" type="s" direction="in"/>
    </method>
    <method name="PromptDone"/>
  </interface>
</node>"#;
/// The shell answers a call in less; the user isn't waited for with it.
const CALL: Duration = Duration::from_secs(10);
/// A dialog that nobody answers is taken away.
const PATIENCE: Duration = Duration::from_secs(120);

pub struct Question<'a> {
    pub message: &'a str,
    pub description: &'a str,
    pub button: &'a str,
}

pub enum Answer {
    Right,
    /// Ask again, with this under the field.
    Wrong(&'static str),
    GiveUp,
}

/// Who asks the user for a password.
pub trait Ask {
    /// Hand what the user types to `check` until it is right. False when the
    /// user closed the question, or nobody could ask it.
    fn password(&self, question: &Question, check: &mut dyn FnMut(&str) -> Answer) -> bool;
}

/// The shell's dialog.
pub struct Shell;

impl Ask for Shell {
    fn password(&self, question: &Question, check: &mut dyn FnMut(&str) -> Answer) -> bool {
        let bus = gio::bus_get_sync(gio::BusType::Session, gio::Cancellable::NONE);
        match bus
            .map_err(|e| e.to_string())
            .and_then(|bus| ask(&bus, question, check))
        {
            Ok(right) => right,
            Err(error) => {
                eprintln!("tuna-ext-passwords: the shell's password dialog: {error}");
                false
            }
        }
    }
}

enum Call {
    Ready { reply: String, exchange: String },
    Done,
}

/// Ask over `bus`, from a main context of its own.
pub fn ask(
    bus: &gio::DBusConnection,
    question: &Question,
    check: &mut dyn FnMut(&str) -> Answer,
) -> Result<bool, String> {
    let context = glib::MainContext::new();
    context
        .with_thread_default(|| {
            static COUNT: AtomicU32 = AtomicU32::new(0);
            let count = COUNT.fetch_add(1, Ordering::Relaxed);
            let path = format!("/org/tuna/extensions/Passwords/prompt{count}");
            let calls = Rc::new(RefCell::new(VecDeque::new()));
            let info = gio::DBusNodeInfo::for_xml(XML)
                .ok()
                .and_then(|node| node.lookup_interface(CALLBACK_IFACE))
                .ok_or("no callback interface")?;
            let queue = calls.clone();
            let registered = bus
                .register_object(&path, &info)
                .method_call(move |_, _, _, _, method, params, invocation| {
                    queue.borrow_mut().push_back(if method == "PromptReady" {
                        let text = |at| {
                            let value = params.child_value(at);
                            value.str().unwrap_or_default().to_owned()
                        };
                        Call::Ready {
                            reply: text(0),
                            exchange: text(2),
                        }
                    } else {
                        Call::Done
                    });
                    invocation.return_value(None);
                })
                .build()
                .map_err(|e| e.to_string())?;
            let dialog = Dialog {
                bus,
                path: glib::variant::ObjectPath::try_from(path).map_err(|e| e.to_string())?,
            };
            let right = dialog.talk(&context, &calls, question, check);
            let _ = dialog.call("StopPrompting", &(dialog.path.clone(),).to_variant());
            let _ = bus.unregister_object(registered);
            right
        })
        .map_err(|e| e.to_string())?
}

struct Dialog<'a> {
    bus: &'a gio::DBusConnection,
    path: glib::variant::ObjectPath,
}

impl Dialog<'_> {
    fn call(&self, method: &str, params: &glib::Variant) -> Result<(), String> {
        self.bus
            .call_sync(
                Some(BUS_NAME),
                OBJECT_PATH,
                PROMPTER_IFACE,
                method,
                Some(params),
                None,
                gio::DBusCallFlags::NONE,
                CALL.as_millis() as i32,
                gio::Cancellable::NONE,
            )
            .map(drop)
            .map_err(|e| e.to_string())
    }

    fn talk(
        &self,
        context: &glib::MainContext,
        calls: &RefCell<VecDeque<Call>>,
        question: &Question,
        check: &mut dyn FnMut(&str) -> Answer,
    ) -> Result<bool, String> {
        let mut exchange = Exchange::new().map_err(|e| format!("{e:?}"))?;
        self.call("BeginPrompting", &(self.path.clone(),).to_variant())?;
        let mut asked = false;
        let mut warning = "";
        loop {
            let (reply, theirs) = match next(context, calls) {
                Some(Call::Ready { reply, exchange }) => (reply, exchange),
                Some(Call::Done) | None => return Ok(false),
            };
            let secret = exchange.receive(&theirs).map_err(|e| format!("{e:?}"))?;
            if asked {
                let Some(secret) = secret.filter(|_| reply == "yes") else {
                    return Ok(false);
                };
                let typed = std::str::from_utf8(&secret).map_err(|e| e.to_string())?;
                match check(typed) {
                    Answer::Right => return Ok(true),
                    Answer::GiveUp => return Ok(false),
                    Answer::Wrong(why) => warning = why,
                }
            }
            asked = true;
            let properties = glib::VariantDict::new(None);
            properties.insert("title", question.message);
            properties.insert("message", question.message);
            properties.insert("description", question.description);
            properties.insert("continue-label", question.button);
            properties.insert("warning", warning);
            let ours = exchange.send(None).map_err(|e| format!("{e:?}"))?;
            let params = glib::Variant::tuple_from_iter([
                self.path.to_variant(),
                "password".to_variant(),
                properties.end(),
                ours.to_variant(),
            ]);
            self.call("PerformPrompt", &params)?;
        }
    }
}

/// The prompter's next call, or `None` after [`PATIENCE`].
fn next(context: &glib::MainContext, calls: &RefCell<VecDeque<Call>>) -> Option<Call> {
    let over = Arc::new(AtomicBool::new(false));
    let mark = over.clone();
    let timer = glib::timeout_source_new(PATIENCE, None, glib::Priority::DEFAULT, move || {
        mark.store(true, Ordering::Relaxed);
        glib::ControlFlow::Break
    });
    timer.attach(Some(context));
    let call = loop {
        if let Some(call) = calls.borrow_mut().pop_front() {
            break Some(call);
        }
        if over.load(Ordering::Relaxed) {
            break None;
        }
        context.iteration(true);
    };
    timer.destroy();
    call
}

/// A typed password in tests.
#[cfg(test)]
pub struct Typed(pub RefCell<Vec<&'static str>>);

#[cfg(test)]
impl Ask for Typed {
    fn password(&self, _: &Question, check: &mut dyn FnMut(&str) -> Answer) -> bool {
        while !self.0.borrow().is_empty() {
            let typed = Zeroizing::new(self.0.borrow_mut().remove(0).to_owned());
            match check(&typed) {
                Answer::Right => return true,
                Answer::Wrong(_) => {}
                Answer::GiveUp => return false,
            }
        }
        false
    }
}
