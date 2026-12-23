#!/usr/bin/env python3
"""GNOME Online Accounts with the patches Ohio carries (tuna/gnome-online-accounts.bst)."""

import base64
import configparser
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/tuna/gnome-online-accounts.bst"
PATCHES = ROOT / "patches/gnome-online-accounts"


class GoaOverrideTests(unittest.TestCase):
    def test_the_junction_replaces_gnome_build_metas_element(self) -> None:
        junction = (ROOT / "elements/gnome-build-meta.bst").read_text()
        self.assertIn(
            "    core-deps/gnome-online-accounts.bst: tuna/gnome-online-accounts.bst\n", junction
        )

    def test_the_element_builds_the_release_with_the_patch_queue(self) -> None:
        element = ELEMENT.read_text()
        self.assertRegex(element, r"url: gnome_downloads:gnome-online-accounts/3\.\d+/gnome-online-accounts-3\.\d+\.\d+\.tar\.xz")
        self.assertIn("- kind: patch_queue\n  path: patches/gnome-online-accounts\n", element)

    def test_the_element_builds_goas_kerberos_provider(self) -> None:
        # Settings > Users > Enterprise Login and Online Accounts' Kerberos
        # row need GOA's kerberos provider and goa-identity-service (#116).
        element = ELEMENT.read_text()
        self.assertRegex(element, r"(?m)^  meson-local: >-\n(?:    .*\n)*?    -Dkerberos=true$")
        self.assertIn("- freedesktop-sdk.bst:components/krb5.bst\n", element)
        proof = (ROOT / "scripts/system-proof.sh").read_text()
        self.assertIn("goa-identity-service", proof)

    def test_the_goa_identity_check_survives_missing_lib_dirs(self) -> None:
        # The guest proof runs under `set -euo pipefail`. `find` exits 1 when
        # one of its search dirs is absent, which used to abort the whole
        # proof before the missing/optional reporting could run.
        proof = (ROOT / "scripts/system-proof.sh").read_text()
        check = next(
            line for line in proof.splitlines() if line.startswith("goa_identity=$(")
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            libexec = root / "libexec"
            libexec.mkdir()
            identity = libexec / "goa-identity-service"
            identity.write_text("")
            check = check.replace(
                "/usr/libexec /usr/lib /usr/lib64",
                f"{libexec} {root / 'lib'} {root / 'lib64'}",
            )
            script = f"""set -euo pipefail
missing=""
{check}
[ -n "$goa_identity" ] || missing="$missing goa-identity-service"
printf 'identity=%s\\nmissing=%s\\n' "$goa_identity" "$missing"
"""
            result = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"identity={identity}", result.stdout)
        self.assertIn("missing=\n", result.stdout)

    def test_every_patch_says_where_it_stands_upstream(self) -> None:
        patches = sorted(PATCHES.glob("*.patch"))
        self.assertTrue(patches)
        for number, patch in enumerate(patches, 1):
            self.assertTrue(patch.name.startswith(f"{number:04d}-"), patch.name)
            self.assertRegex(
                patch.read_text(),
                r"\nUpstream-Status: (Submitted|Pending|Inappropriate|Accepted|Backport)",
                patch.name,
            )

    def test_the_matrix_provider_is_carried(self) -> None:
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("src/goabackend/goamatrixprovider.c", text)
        self.assertIn('<interface name="org.gnome.OnlineAccounts.Matrix">', text)
        # The PKCE verifier no longer comes from a time-seeded PRNG (GOA#468).
        self.assertTrue(re.search(r"^-  rand = g_rand_new_with_seed \(time \(NULL\)\);$", text, re.M))
        # Found by the Matrix account journey in an Ohio VM (tuna-desktop#1546):
        # an icon name that exists, and no refresh on every call for MAS's
        # five-minute tokens.
        self.assertIn('"chat-message-new-symbolic"', text)
        self.assertIn("goa_matrix_refresh_margin (lifetime)", text)

    def test_removing_a_nextcloud_account_deletes_its_app_password(self) -> None:
        # Login Flow v2's app password stayed valid on the server (#358). The
        # patch carries its own goa-daemon test against a fake server.
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn('+#define APP_PASSWORD_PATH        "/ocs/v2.php/core/apppassword"\n', text)
        self.assertRegex(text, r"\n\+  provider_class->remove_account += remove_account;\n")
        self.assertIn("+++ b/src/daemon/test-nextcloud-remove.py\n", text)

    def test_the_mail_oauth_protocol_half_is_carried_but_not_shipped(self) -> None:
        # draft-ietf-mailmaint-oauth-public (#359). Until the provider lands,
        # the module is compiled into its own test only.
        patch = next(PATCHES.glob("0011-*.patch")).read_text()
        for name in ("goamailoauth.c", "goamailoauth.h", "test-mail-oauth.c"):
            self.assertIn(f"+++ b/src/goabackend/{name}\n", patch)
        self.assertIn("+test('mail-oauth', test_mail_oauth,", patch)
        self.assertNotRegex(patch, r"(?m)^\+  'goamailoauth\.c',$")
        self.assertIn("# - 0011 ", ELEMENT.read_text())

    def test_sandboxed_apps_get_credentials_by_grant_only(self) -> None:
        # The caller filter (#361). Its own tests cover what it decides; this
        # covers that goa-daemon uses it, and what Ohio grants.
        patch = next(PATCHES.glob("0012-*.patch")).read_text()
        self.assertIn("+++ b/src/daemon/goacallerfilter.c\n", patch)
        self.assertIn("+test('caller-filter', test_caller_filter,", patch)
        self.assertIn('+  self->caller_filter = goa_caller_filter_new ("/proc", ADMIN_GRANTS_DIR, SHIPPED_GRANTS_DIR);\n', patch)
        # Attached to a new account object before it gets its interfaces,
        # which goa-daemon does before the export.
        self.assertRegex(
            patch,
            r"\n       object = goa_object_skeleton_new \(object_path\);\n"
            r"(?:\+ +/\*.*\*/\n)?"
            r"\+      goa_caller_filter_attach \(self->caller_filter, G_DBUS_OBJECT_SKELETON \(object\)\);\n"
            r"       if \(update_account_object \(self,\n",
        )
        grants = {}
        for app, body in re.findall(
            r"\n\+\+\+ b/data/sandbox-grants\.d/(.+)\.conf\n@@ .* @@\n((?:\+.*\n)+)", patch
        ):
            grant = configparser.ConfigParser(interpolation=None)
            grant.read_string(re.sub(r"(?m)^\+", "", body))
            grants[app] = grant["Grant"]["Features"].rstrip(";").split(";")
            # Anyone can publish a Flatpak with this app id: the grant is for
            # the packages that the publisher's key signed.
            for key in grant["Grant"]["GPGKey"].split(";"):
                self.assertGreater(len(base64.b64decode(key, validate=True)), 200, app)
        self.assertEqual(patch.count("+++ b/data/sandbox-grants.d/"), len(grants))
        self.assertIn("- freedesktop-sdk.bst:components/gnupg.bst\n", ELEMENT.read_text())
        for app in ("org.tunaos.lifafa", "co.hyprlab.Hylki"):
            self.assertEqual(sorted(grants[app]), ["calendar", "contacts", "mail"], app)
        for app, features in grants.items():
            self.assertNotIn("chat", features, app)
            self.assertIn(f"+    'sandbox-grants.d/{app}.conf',\n", patch)
        self.assertIn("# - 0012 ", ELEMENT.read_text())

    def test_ci_runs_the_caller_filter_tests(self) -> None:
        script = (ROOT / "scripts/goa-caller-filter-test.sh").read_text()
        self.assertRegex(script, r"(?m)^meson test .* caller-filter$")
        self.assertIn("--fuzz=0", script)
        workflow = (ROOT / ".github/workflows/test.yml").read_text()
        self.assertIn("run: scripts/goa-caller-filter-test.sh\n", workflow)
        self.assertIn("goa_filter: ${{ steps.classify.outputs.goa_filter }}\n", workflow)
        self.assertIn('echo "goa_filter=$goa_filter"\n', workflow)
        self.assertIn(
            "patches/gnome-online-accounts/*|elements/tuna/gnome-online-accounts.bst"
            "|scripts/goa-caller-filter-test.sh) goa_filter=true",
            workflow,
        )

    def test_ci_runs_the_sign_in_tests(self) -> None:
        script = (ROOT / "scripts/goa-provider-test.sh").read_text()
        self.assertRegex(script, r"(?m)^meson test .* matrix-auth mail-oauth$")
        self.assertIn("--fuzz=0", script)
        workflow = (ROOT / ".github/workflows/test.yml").read_text()
        self.assertIn("run: scripts/goa-provider-test.sh\n", workflow)
        self.assertIn(
            "patches/gnome-online-accounts/*|elements/tuna/gnome-online-accounts.bst"
            "|scripts/goa-provider-test.sh) goa=true",
            workflow,
        )


if __name__ == "__main__":
    unittest.main()
