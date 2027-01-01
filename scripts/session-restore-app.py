#!/usr/bin/python3
"""The app scripts/session-restore-proof.sh restores: one window holding a
line of text, saved and restored through GtkRestorable.

    session-restore-app.py REPORT [TEXT]
    session-restore-app.py --plain REPORT

TEXT fills a window that had nothing restored. Each window appends
"<restore reason> <text>" to REPORT once it is on screen. With --plain it is
an ordinary app with an id of its own that saves nothing, and appends "plain".
"""
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

APP_ID = "org.tunaos.SessionRestoreProof"


class Window(Gtk.ApplicationWindow, Gtk.Restorable):
    __gtype_name__ = "OhioSessionRestoreProofWindow"

    def __init__(self, app, report, text):
        super().__init__(application=app, title="Session Restore Proof")
        self.report = report
        self.reason = "new"
        self.entry = Gtk.Entry(text=text)
        self.set_child(self.entry)
        self.connect("map", lambda *_: GLib.timeout_add(1000, self.write_report))

    def write_report(self):
        with open(self.report, "a", encoding="utf-8") as report:
            report.write(f"{self.reason} {self.entry.get_text()}\n")
        return GLib.SOURCE_REMOVE

    def do_save_state(self, context):
        context.insert_value("text", GLib.Variant("s", self.entry.get_text()))

    def do_restore_state(self, context):
        value = context.lookup_value("text", GLib.VariantType("s"))
        if value is not None:
            self.reason = context.get_reason().value_nick
            self.entry.set_text(value.get_string())


def plain(argv):
    def activate(app):
        window = Gtk.ApplicationWindow(application=app, title="Plain Restore Proof")

        def write_report():
            with open(argv[2], "a", encoding="utf-8") as report:
                report.write("plain\n")
            return GLib.SOURCE_REMOVE

        window.connect("map", lambda *_: GLib.timeout_add(1000, write_report))
        window.present()

    app = Gtk.Application(application_id=f"{APP_ID}Plain")
    app.connect("activate", activate)
    return app.run([argv[0]])


def main(argv):
    if argv[1] == "--plain":
        return plain(argv)
    report = argv[1]
    text = argv[2] if len(argv) > 2 else ""
    app = Gtk.Application(application_id=APP_ID, support_save=True)
    app.connect("restore-window", lambda app, _context: Window(app, report, "").present())
    app.connect("activate", lambda app: app.get_windows() or Window(app, report, text).present())
    # `gapplication action APP_ID quit` saves and ends it.
    quit_action = Gio.SimpleAction(name="quit")
    quit_action.connect("activate", lambda *_: app.quit())
    app.add_action(quit_action)
    return app.run([argv[0]])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
