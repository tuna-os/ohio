#!/usr/bin/env python3
"""The Tailscale setup app's sign-in link, with and without a web browser."""

import importlib.machinery
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest import mock


SCRIPT = Path(__file__).resolve().parents[1] / "files/tailscale/dakota-tailscale-setup"
URI = "https://login.example.test/a/0000"


def load():
    """Import the shipped script with stand-ins for GTK, which tests lack."""
    gi = types.ModuleType("gi")
    gi.require_version = lambda *_: None
    repository = types.ModuleType("gi.repository")
    for name in ("Adw", "Gio", "GLib", "Gtk", "Pango"):
        setattr(repository, name, mock.MagicMock(name=name))
    repository.Adw.Application = object
    loader = importlib.machinery.SourceFileLoader("tailscale_setup", str(SCRIPT))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader)
    )
    with mock.patch.dict(sys.modules, {"gi": gi, "gi.repository": repository}):
        loader.exec_module(module)
    return module


class SignInLinkTests(unittest.TestCase):
    def show(self, browser):
        module = load()
        module.Gio.AppInfo.get_default_for_uri_scheme.return_value = browser
        app = module.Setup.__new__(module.Setup)
        app.cancelled = mock.Mock(is_set=mock.Mock(return_value=False))
        for name in ("link", "address", "copy", "message", "spinner", "button"):
            setattr(app, name, mock.Mock(name=name))
        app.link.get_uri.return_value = URI
        app.show_login(URI)
        return module, app

    def test_without_a_browser_the_link_is_shown_and_not_opened(self):
        module, app = self.show(None)
        module.Gio.AppInfo.launch_default_for_uri_async.assert_not_called()
        app.link.set_visible.assert_called_with(False)
        app.address.set_label.assert_called_with(URI)
        app.address.set_visible.assert_called_with(True)
        app.copy.set_visible.assert_called_with(True)
        self.assertIn("No web browser", app.message.set_label.call_args.args[0])

    def test_with_a_browser_the_link_is_opened_and_stays_copyable(self):
        module, app = self.show(object())
        module.Gio.AppInfo.launch_default_for_uri_async.assert_called_once()
        app.link.set_visible.assert_called_with(True)
        app.address.set_label.assert_called_with(URI)
        app.address.set_visible.assert_called_with(True)
        app.copy.set_visible.assert_called_with(True)

    def test_pressing_the_link_starts_the_browser_without_the_portal(self):
        module, app = self.show(object())
        launch = module.Gio.AppInfo.launch_default_for_uri_async
        launch.reset_mock()
        # True stops LinkButton from also asking the desktop portal.
        self.assertIs(app.open_link(app.link), True)
        self.assertEqual(launch.call_args.args[0], URI)


if __name__ == "__main__":
    unittest.main()
