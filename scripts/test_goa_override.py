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

    def test_matrix_discovery_maps_resolver_errors(self) -> None:
        patch_0027 = (
            PATCHES / "0027-matrix-Map-G_RESOLVER_ERROR-in-discovery-to-Couldn-t.patch"
        ).read_text()
        self.assertIn("G_RESOLVER_ERROR_NOT_FOUND", patch_0027)
        self.assertIn("G_RESOLVER_ERROR_TEMPORARY_FAILURE", patch_0027)
        self.assertIn("G_RESOLVER_ERROR_INTERNAL", patch_0027)
        self.assertNotIn("local_error->domain == G_RESOLVER_ERROR", patch_0027)
        self.assertIn("Couldn't find that server", patch_0027)
        self.assertIn("/matrix/discover/resolver-error", patch_0027)

    def test_matrix_callback_closes_window_after_sign_in(self) -> None:
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("window.close()", text)
        self.assertIn("/matrix/loopback/closes-window-after-sign-in", text)

    def test_matrix_provider_icon_is_installed(self) -> None:
        import xml.etree.ElementTree as ET

        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("+++ b/data/icons/scalable/goa-account-matrix.svg\n", text)
        self.assertIn("+'goa-account-matrix.svg'", text.replace(" ", ""))
        self.assertIn('"goa-account-matrix"', text)
        match = re.search(
            r"\n\+\+\+ b/data/icons/scalable/goa-account-matrix\.svg\n@@ .* @@\n((?:\+.*\n)+)",
            text,
        )
        self.assertIsNotNone(match)
        svg = re.sub(r"(?m)^\+", "", match.group(1))
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertEqual(root.attrib.get("viewBox"), "0 0 128 128")

    def test_discovery_is_carried_and_tested_in_the_build(self) -> None:
        # Discovery from one address (#357): a library and its unit tests.
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("+++ b/src/goabackend/goadiscovery.c\n", text)
        self.assertIn("\n+test('discovery', test_discovery,", text)
        # A build only runs the tests its element names. The fake https
        # servers need GIO's TLS backend; without it the test is skipped.
        element = ELEMENT.read_text()
        self.assertRegex(element, r"(?m)^      meson test -C %\{build-dir\} .*\bdiscovery matrix-auth$")
        build_depends = element.split("\nbuild-depends:\n")[1].split("\ndepends:\n")[0]
        self.assertIn("- gnome-build-meta.bst:sdk/glib-networking.bst\n", build_depends)

    def test_removing_a_nextcloud_account_deletes_its_app_password(self) -> None:
        # Login Flow v2's app password stayed valid on the server (#358). The
        # patch carries its own goa-daemon test against a fake server.
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn('+#define APP_PASSWORD_PATH        "/ocs/v2.php/core/apppassword"\n', text)
        self.assertRegex(text, r"\n\+  provider_class->remove_account += remove_account;\n")
        self.assertIn("+++ b/src/daemon/test-nextcloud-remove.py\n", text)

    def test_the_mail_oauth_protocol_half_is_carried_but_not_shipped(self) -> None:
        # draft-ietf-mailmaint-oauth-public (#359). On its own, the module is
        # compiled into its test only.
        patch = next(PATCHES.glob("0011-*.patch")).read_text()
        for name in ("goamailoauth.c", "goamailoauth.h", "test-mail-oauth.c"):
            self.assertIn(f"+++ b/src/goabackend/{name}\n", patch)
        self.assertIn("+test('mail-oauth', test_mail_oauth,", patch)
        self.assertNotRegex(patch, r"(?m)^\+  'goamailoauth\.c',$")
        self.assertIn("# - 0011 ", ELEMENT.read_text())

    def test_the_tuta_helper_client_is_carried_but_not_shipped(self) -> None:
        # The session boundary for Tuta accounts (#399). Using the unofficial
        # SDK is a maintainer's decision: nothing but the test builds it.
        patch = next(PATCHES.glob("0018-*.patch")).read_text()
        for name in ("goatutahelper.c", "goatutahelper.h", "test-tuta-helper.c", "test-tuta-helper.py"):
            self.assertIn(f"+++ b/src/goabackend/{name}\n", patch)
        self.assertIn("+test('tuta-helper', test_tuta_helper,", patch)
        self.assertNotRegex(patch, r"(?m)^\+  'goatutahelper\.c',$")
        self.assertNotIn("libgoa_backend_sources", patch)
        self.assertIn("# - 0018 ", ELEMENT.read_text())

    def test_the_mail_oauth_provider_is_carried_but_off(self) -> None:
        # It touches sign-in, so turning it on is a decision of its own
        # (#359). evolution-data-server knows its type (#368).
        patch = next(PATCHES.glob("0013-*.patch")).read_text()
        self.assertIn("+++ b/src/goabackend/goamailoauthprovider.c\n", patch)
        self.assertIn("+++ b/src/daemon/test-mail-oauth-daemon.py\n", patch)
        self.assertRegex(patch, r"(?m)^\+option\('mail_oauth', type: 'boolean', value: false,")
        self.assertRegex(
            patch,
            r"(?m)^\+if enable_mail_oauth\n"
            r"\+  libgoa_backend_sources \+= files\('goamailoauth\.c', 'goamailoauthprovider\.c'\)\n"
            r"\+endif$",
        )
        self.assertIn("# - 0013 ", ELEMENT.read_text())

    def test_the_mail_oauth_provider_has_calendar_and_contacts_but_is_off(self) -> None:
        # CalDAV and CardDAV for the same provider (#365), still not shipped.
        patch = next(PATCHES.glob("0015-*.patch")).read_text()
        self.assertIn('+#define GOA_MAIL_OAUTH_SCOPE_CALENDARS "urn:ietf:params:oauth:scope:calendars"\n', patch)
        self.assertIn('+#define GOA_MAIL_OAUTH_SCOPE_CONTACTS  "urn:ietf:params:oauth:scope:contacts"\n', patch)
        for feature in ("CALENDAR", "CONTACTS"):
            self.assertRegex(patch, rf"(?m)^\+ +GOA_PROVIDER_FEATURE_{feature}\b")
        for test in ("src/goabackend/test-mail-oauth.c", "src/daemon/test-mail-oauth-daemon.py"):
            self.assertIn(f"+++ b/{test}\n", patch)
        self.assertNotIn("+++ b/meson_options.txt\n", patch)
        self.assertIn("# - 0015 ", ELEMENT.read_text())

    def test_the_mail_oauth_client_registers_as_tuna_accounts(self) -> None:
        # The sign-in page shows the client name (#387).
        patch = next(PATCHES.glob("0016-*.patch")).read_text()
        self.assertIn('+#define GOA_MAIL_OAUTH_CLIENT_NAME "Tuna Accounts"\n', patch)
        self.assertIn('+  add_string (builder, "client_name", GOA_MAIL_OAUTH_CLIENT_NAME);\n', patch)
        self.assertIn(
            '+  g_assert_cmpstr (json_object_get_string_member (request, "client_name"), ==, "Tuna Accounts");\n',
            patch,
        )
        # Nothing else: the Matrix client keeps its name.
        self.assertEqual(
            re.findall(r"(?m)^\+\+\+ b/(.+)$", patch),
            [f"src/goabackend/{name}" for name in ("goamailoauth.c", "goamailoauth.h", "test-mail-oauth.c")],
        )
        self.assertIn("# - 0016 ", ELEMENT.read_text())

    def test_the_icloud_provider_is_carried_but_off(self) -> None:
        # One sign-in for iCloud mail, calendar and contacts (#396). It waits
        # for a check with a real Apple Account before it ships.
        patch = next(PATCHES.glob("0020-*.patch")).read_text()
        for name in ("goaicloud.c", "goaicloudprovider.c", "test-icloud.c"):
            self.assertIn(f"+++ b/src/goabackend/{name}\n", patch)
        self.assertIn("+++ b/src/daemon/test-icloud-daemon.py\n", patch)
        self.assertRegex(patch, r"(?m)^\+option\('icloud', type: 'boolean', value: false,")
        self.assertRegex(
            patch,
            r"(?m)^\+if enable_icloud\n"
            r"\+  libgoa_backend_sources \+= files\('goaicloud\.c', 'goaicloudprovider\.c'\)\n"
            r"\+endif$",
        )
        self.assertIn("# - 0020 ", ELEMENT.read_text())
        script = (ROOT / "scripts/goa-provider-test.sh").read_text()
        self.assertIn("'#undef GOA_ICLOUD_ENABLED' \"$work/image/config.h\"", script)

    def test_the_account_group_logic_is_carried_but_not_shipped(self) -> None:
        # The accounts of one address, added and removed together (#360). No
        # dialog uses the module yet; the Group property is in goa-daemon.
        patch = next(PATCHES.glob("0021-*.patch")).read_text()
        for name in ("goaaccountgroup.c", "goaaccountgroup.h", "test-account-group.c"):
            self.assertIn(f"+++ b/src/goabackend/{name}\n", patch)
        self.assertIn("+test('account-group', test_account_group,", patch)
        self.assertNotRegex(patch, r"(?m)^\+  'goaaccountgroup\.c',$")
        self.assertNotIn("libgoa_backend_sources", patch)
        self.assertIn('+    <property name="Group" type="s" access="read"/>\n', patch)
        self.assertRegex(patch, r"(?m)^\+ +goa_account_set_group \(account, ")
        self.assertIn("# - 0021 ", ELEMENT.read_text())

    def test_discovery_names_icloud_only_when_it_is_built(self) -> None:
        # Apple's mail domains (#396). Without the provider, discovery must
        # not name it.
        patch = next(PATCHES.glob("0022-*.patch")).read_text()
        self.assertRegex(patch, r"(?m)^\+#ifdef GOA_ICLOUD_ENABLED\n\+  if \(is_icloud \(discovery->domain\)\)$")
        self.assertIn('+  const char *apple[] = { "icloud.com", "me.com", "mac.com", NULL };\n', patch)
        # The account group plans the provider that discovery names (#360).
        self.assertIn('+  else if (g_strcmp0 (discovery->provider, "icloud") == 0)\n', patch)
        self.assertIn('+  g_test_add_func ("/account-group/plan-icloud", test_plan_icloud);\n', patch)
        self.assertIn("# - 0022 ", ELEMENT.read_text())

    def test_only_the_test_build_option_turns_the_mail_oauth_provider_on(self) -> None:
        # Published images have no OAuth mail provider; the live check of the
        # sign-in needs one (#387).
        variables = ELEMENT.read_text().split("\nvariables:\n")[1].split("\nconfig:\n")[0]
        settings = [line for line in variables.splitlines() if not line.lstrip().startswith("#")]
        self.assertEqual(
            "\n".join(settings).rstrip(),
            "  goa-icloud: 'false'\n"
            "  meson-local: >-\n"
            "    -Dkerberos=true\n"
            "    -Dicloud=%{goa-icloud}\n"
            "  (?):\n"
            "  - goa_icloud == true:\n"
            "      goa-icloud: 'true'\n"
            "  - goa_mail_oauth == true:\n"
            "      meson-local: >-\n"
            "        -Dkerberos=true -Dmail_oauth=true -Dicloud=%{goa-icloud}",
        )
        self.assertEqual(ELEMENT.read_text().count("-Dmail_oauth"), 1)
        project = (ROOT / "project.conf").read_text()
        self.assertRegex(
            project,
            r"(?m)^  goa_mail_oauth:\n    type: bool\n    description: .*not for published images.*\n"
            r"    default: false$",
        )
        self.assertRegex(
            project,
            r"(?m)^  goa_icloud:\n    type: bool\n    description: .*not for published images.*\n"
            r"    default: false$",
        )
        # A merge can leave an option's text inside the (?): list below, where
        # BuildStream refuses to load the project.
        options = project.split("\noptions:\n")[1]
        options = re.split(r"(?m)^(?=[^ #\n])", options)[0]
        for name in ("goa_mail_oauth", "goa_icloud"):
            self.assertIn(f"\n  {name}:\n", options)
        # Neither CI nor a recipe sets either.
        callers = [ROOT / "Justfile", ROOT / "iso.justfile"]
        callers += [path for path in (ROOT / ".github").rglob("*") if path.is_file()]
        self.assertGreater(len(callers), 2)
        for path in callers:
            self.assertNotIn(b"mail_oauth", path.read_bytes(), path)
            self.assertNotIn(b"goa_icloud", path.read_bytes(), path)

    def test_the_build_options_are_declared_under_options(self) -> None:
        # A merge once moved an option below the top-level condition, and
        # BuildStream then refused to load the project.
        project = (ROOT / "project.conf").read_text()
        options = re.split(r"(?m)^(?=[^\s#])", project.split("\noptions:\n")[1])[0]
        for name in ("goa_mail_oauth", "goa_icloud", "aurora"):
            self.assertIn(f"\n  {name}:\n", options)

    def read_options(self, name: str, element: str) -> subprocess.CompletedProcess:
        """Runs the lines of a test script that read the meson options."""
        script = (ROOT / "scripts" / name).read_text()
        reader = re.search(r"(?ms)^# The element's options\b.*?^done$", script)
        self.assertIsNotNone(reader, name)
        with tempfile.NamedTemporaryFile("w", suffix=".bst") as copy:
            copy.write(element)
            copy.flush()
            return subprocess.run(
                ["bash", "-c", f'set -euo pipefail; element=$1\n{reader[0]}\nprintf "%s\\n" "${{options[@]}}"',
                 "bash", copy.name],
                text=True, capture_output=True,
            )

    def test_the_test_scripts_read_the_images_options_only(self) -> None:
        # With the element's variables resolved, and not those of a test build
        # branch: or the check that the image leaves a provider out would test
        # the wrong build.
        element = ELEMENT.read_text()
        off = "\n  goa-icloud: 'false'\n"
        self.assertIn(off, element)
        for name in ("goa-provider-test.sh", "goa-patched-source.sh"):
            for icloud, text in (("false", element), ("true", element.replace(off, "\n  goa-icloud: 'true'\n"))):
                result = self.read_options(name, text)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, f"-Dkerberos=true\n-Dicloud={icloud}\n", name)

    def test_the_test_scripts_refuse_an_option_they_cannot_read(self) -> None:
        # A skipped option would build with meson's default instead.
        element = ELEMENT.read_text()
        line = "\n    -Dicloud=%{goa-icloud}\n"
        self.assertIn(line, element)
        broken = {
            "unknown variable": element.replace(line, "\n    -Dicloud=%{other}\n"),
            "no default": element.replace("\n  goa-icloud: 'false'\n", "\n"),
            "two on a line": element.replace(line, "\n    -Dicloud=true -Dman=true\n"),
            "deeper": element.replace(line, "\n      -Dicloud=true\n"),
        }
        for name in ("goa-provider-test.sh", "goa-patched-source.sh"):
            for case, text in broken.items():
                result = self.read_options(name, text)
                self.assertNotEqual(result.returncode, 0, f"{name}: {case}")
                self.assertIn("cannot read", result.stderr, f"{name}: {case}")

    def test_sandboxed_apps_get_credentials_by_grant_only(self) -> None:
        # The caller filter (#361). Its own tests cover what it decides; this
        # covers that goa-daemon uses it, and what Ohio grants.
        patch = next(PATCHES.glob("0014-*.patch")).read_text()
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
        self.assertIn("# - 0014 ", ELEMENT.read_text())

    def test_ci_runs_the_caller_filter_tests(self) -> None:
        # Both build what the image builds: the whole queue, with no fuzz.
        source = (ROOT / "scripts/goa-patched-source.sh").read_text()
        self.assertIn("--fuzz=0", source)
        script = (ROOT / "scripts/goa-caller-filter-test.sh").read_text()
        self.assertRegex(script, r"(?m)^meson test .* caller-filter$")
        self.assertIn('. "$root/scripts/goa-patched-source.sh"\n', script)
        workflow = (ROOT / ".github/workflows/test.yml").read_text()
        self.assertIn("run: scripts/goa-caller-filter-test.sh\n", workflow)
        self.assertIn("goa_filter: ${{ steps.classify.outputs.goa_filter }}\n", workflow)
        self.assertIn('echo "goa_filter=$goa_filter"\n', workflow)
        self.assertIn(
            "patches/gnome-online-accounts/*|elements/tuna/gnome-online-accounts.bst"
            "|scripts/goa-patched-source.sh|scripts/goa-caller-filter-test.sh"
            "|scripts/goa-caller-filter-flatpak-test.sh) goa_filter=true",
            workflow,
        )

    def test_ci_runs_the_published_lifafa_against_the_filter(self) -> None:
        # The other tests of the filter imitate Flatpak. This one is the real
        # sandbox, D-Bus proxy and package, so it must not be weakened.
        script = (ROOT / "scripts/goa-caller-filter-flatpak-test.sh").read_text()
        self.assertIn('. "$root/scripts/goa-patched-source.sh"\n', script)
        self.assertIn("app=org.tunaos.lifafa\n", script)
        self.assertIn("https://tuna-os.github.io/lifafa/repo/", script)
        self.assertIn("--gpg-import=", script)
        self.assertIn('flatpak run --user --command=gdbus "$app" call --session', script)
        for weaker in ("no-gpg-verify", "-name=", "--socket", "--filesystem", "flatpak override"):
            self.assertNotIn(weaker, script)
        workflow = (ROOT / ".github/workflows/test.yml").read_text()
        job = workflow.split("\n  goa-caller-filter-flatpak:\n")[1]
        job = re.split(r"\n  (?=\S)", job)[0]
        self.assertIn("name: GNOME Online Accounts caller filter (Flatpak)\n", job)
        self.assertIn("needs.changes.outputs.goa_filter == 'true'", job)
        self.assertIn("persist-credentials: false\n", job)
        self.assertIn("run: scripts/goa-caller-filter-flatpak-test.sh\n", job)
        self.assertNotIn("secrets.", job)
        self.assertNotIn("permissions:", job)
        self.assertNotIn("continue-on-error", job)
        justfile = (ROOT / "Justfile").read_text()
        self.assertIn(
            "\ntest-goa-caller-filter-flatpak:\n    scripts/goa-caller-filter-flatpak-test.sh\n", justfile
        )

    def test_a_sign_in_may_end_early(self) -> None:
        # A quit before the loopback thread ran its loop was lost, and the
        # sign-in then waited for that thread for ever. A dialog that was
        # closed meanwhile was used after it was freed.
        patch = next(PATCHES.glob("0017-*.patch")).read_text()
        self.assertIn("\n-      g_main_loop_quit (self->loop);\n", patch)
        self.assertIn("\n+      g_source_attach (source, self->context);\n", patch)
        self.assertEqual(patch.count("+  data->dialog = g_object_ref (goa_provider_dialog_new (provider, client, parent));"), 4)
        self.assertIn("# - 0017 ", ELEMENT.read_text())

    def test_the_tuta_provider_is_not_in_the_image(self) -> None:
        patch = next(PATCHES.glob("0023-*.patch")).read_text()
        self.assertIn("+option('tuta', type: 'boolean', value: false,", patch)
        self.assertIn('+  return g_strdup (_("Tuta (unofficial)"));\n', patch)
        element = ELEMENT.read_text()
        self.assertIn("# - 0023 ", element)
        options = "\n".join(line for line in element.splitlines() if not line.startswith("#"))
        self.assertNotIn("tuta", options)

    def test_apps_use_tuta_mail_only_in_a_build_with_the_provider(self) -> None:
        patch = next(PATCHES.glob("0026-*.patch")).read_text()
        self.assertIn(
            "+if enable_tuta\n+  dbus_ifaces += files('tuta-dbus-interfaces.xml')\n+endif\n", patch
        )
        # The session and the sign-in are goa-daemon's alone.
        ops = patch.split("+static const char * const mail_ops[] = {\n")[1].split("+  NULL\n")[0]
        ops = set(re.findall(r'"(\w+)"', ops))
        self.assertIn("send", ops)
        self.assertFalse(ops & {"login", "cancel_sign_in", "revoke", "serve", "watch", "contact_passwords"})
        self.assertIn("# - 0026 ", ELEMENT.read_text())
        # The tests with the provider on include the sandboxed callers'.
        script = (ROOT / "scripts/goa-provider-test.sh").read_text()
        self.assertIn(" caller-filter\n", script)

    def test_nothing_at_run_time_chooses_the_tuta_helper(self) -> None:
        # It gets the password.
        patch = next(PATCHES.glob("0023-*.patch")).read_text()
        provider = patch.split("diff --git a/src/goabackend/goatutaprovider.c ")[1].split("\ndiff --git ")[0]
        self.assertNotIn("getenv", provider)
        self.assertNotIn("g_settings", provider)
        self.assertEqual(
            re.findall(r"goa_tuta_helper_new \((\w+)", provider), ["GOA_TUTA_HELPER"] * 3
        )

    def test_goa_conf_still_turns_accounts_off(self) -> None:
        # The check for accounts without switches is in every build, the
        # image too: it must not look at the features that goa.conf filtered.
        patch = next(PATCHES.glob("0023-*.patch")).read_text()
        self.assertIn(
            "+      && (GOA_PROVIDER_GET_CLASS (self)->get_provider_features (self)"
            " & ~GOA_PROVIDER_FEATURE_BRANDED) != 0)\n",
            patch,
        )
        # The daemon test of it writes goa.conf, so the test build has a
        # sysconfdir of its own, and nothing else runs meanwhile.
        script = (ROOT / "scripts/goa-provider-test.sh").read_text()
        self.assertIn('--sysconfdir="$work/etc"', script)
        self.assertIn("\n+    is_parallel: false,\n", patch)

    def test_the_preset_flows_are_tested_in_the_real_providers(self) -> None:
        # A preset fills a provider's own dialog (#360), so its test runs the
        # providers and not stand-ins for them.
        patch = next(PATCHES.glob("0025-*.patch")).read_text()
        self.assertIn("+++ b/src/goabackend/test-preset-dialog.c\n", patch)
        self.assertIn("+    dependencies: [libgoa_backend_dep, ", patch)
        self.assertIn("+    test('preset-dialog', xvfb_run, ", patch)
        self.assertIn("# - 0025 ", ELEMENT.read_text())

    def test_discovery_names_tuta_only_when_it_is_built(self) -> None:
        # Tuta's mail domains (#399). Without the provider, discovery must
        # not name it.
        patch = next(PATCHES.glob("0024-*.patch")).read_text()
        self.assertRegex(patch, r"(?m)^\+#ifdef GOA_TUTA_ENABLED\n\+  if \(is_tuta \(discovery->domain\)\)$")
        self.assertIn(
            '+  const char *tuta[] = { "tuta.com", "tutanota.com", "tutanota.de",'
            ' "tutamail.com", "tuta.io", "keemail.me", NULL };\n',
            patch,
        )
        # The account group plans that provider, with no mail server but Tuta's own.
        self.assertIn("+  else if (g_strcmp0 (discovery->provider, GOA_TUTA_NAME) == 0)\n", patch)
        self.assertEqual(re.findall(r'(?m)^\+ +add_host \(hosts, "([^"]+)"\);$', patch), ["app.tuta.com"])
        self.assertIn('+  g_test_add_func ("/account-group/plan-tuta", test_plan_tuta);\n', patch)
        self.assertIn("# - 0024 ", ELEMENT.read_text())
        # The test build has the provider; the tests run without it too.
        script = (ROOT / "scripts/goa-provider-test.sh").read_text()
        self.assertIn('meson compile -C "$work/image" test-discovery test-account-group\n', script)
        self.assertIn(
            'meson test -C "$work/image" --no-rebuild --print-errorlogs discovery account-group\n', script
        )

    def test_ci_runs_the_sign_in_tests(self) -> None:
        script = (ROOT / "scripts/goa-provider-test.sh").read_text()
        self.assertRegex(script, r"(?m)^meson test .* discovery matrix-auth icloud icloud-daemon mail-oauth mail-oauth-daemon tuta-helper tuta-daemon tuta-dialog account-group account-preset preset-dialog nextcloud-remove caller-filter$")
        # The image's options leave the provider out; the test build has it.
        self.assertIn("'#undef GOA_MAIL_OAUTH_ENABLED' \"$work/image/config.h\"", script)
        self.assertRegex(script, r'(?m)^meson setup "\$work/build" .* -Dmail_oauth=true -Dicloud=true \\$')
        self.assertIn("'#undef GOA_TUTA_ENABLED' \"$work/image/config.h\"", script)
        self.assertIn('-Dtuta=true -Dtuta_helper="$work/src/src/goabackend/test-tuta-helper.py"\n', script)
        # Meson calls a skipped daemon test a success; CI has the tools for it.
        self.assertIn('"result": "SKIP"', script)
        self.assertIn("--fuzz=0", script)
        workflow = (ROOT / ".github/workflows/test.yml").read_text()
        self.assertIn("run: scripts/goa-provider-test.sh\n", workflow)
        job = workflow.split("\n  goa-providers:\n")[1]
        for package in ("dbus-daemon", "gnome-keyring", "libglib2.0-bin", "xauth", "xvfb"):
            self.assertRegex(job, rf"\s{re.escape(package)}\s")
        self.assertIn(
            "patches/gnome-online-accounts/*|elements/tuna/gnome-online-accounts.bst"
            "|scripts/goa-provider-test.sh) goa=true",
            workflow,
        )


if __name__ == "__main__":
    unittest.main()
