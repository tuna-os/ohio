import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import release_notes as notes


class Repo:
    def __init__(self, path):
        self.path = str(path)
        Path(path).mkdir()
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", self.path, "-c", "user.name=t", "-c", "user.email=t@t",
             "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
            check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, message, files=None):
        for name, text in (files or {}).items():
            file = Path(self.path, name)
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")


def pin(commit):
    return {notes.PIN: f"sources:\n  ref: v1.0.0-beta.4-9-g{commit}\n"}


class ReleaseNotesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ohio = Repo(Path(tmp.name, "ohio"))
        self.desktop = Repo(Path(tmp.name, "desktop"))
        first = self.desktop.commit("feat: before the range")
        self.desktop.commit("Merge pull request #7 from a/b\n\nfeat(runa): a new dock")
        self.desktop.commit("fix(compositor): no flicker, thanks @someone (#8)")
        self.desktop.commit("test(runa): only a test (#9)")
        self.desktop.commit("fix(ci): only the pipeline")
        last = self.desktop.commit("perf: faster start")
        self.old = self.ohio.commit("chore: start", {
            **pin(first), "changelog.d/fixed-old.md": "An old fix.\n"})
        self.noted = self.ohio.commit("fix: noted", {
            "changelog.d/added-printing.md": "Printers\nwork.\n"})
        self.new = self.ohio.commit("fix: silent fix (#3)", pin(last))

    def body(self):
        return notes.render(self.ohio.path, self.desktop.path, self.old,
                            self.new, "testing")

    def test_lists_only_what_the_newer_image_added(self):
        body = self.body()
        self.assertIn("### New\n\n- Printers work.\n", body)
        self.assertNotIn("An old fix", body)
        self.assertNotIn("before the range", body)

    def test_lists_ohio_changes_without_a_note_once(self):
        body = self.body()
        self.assertIn(f"- Fixed: Silent fix ([#3]({notes.OHIO_URL}/pull/3))", body)
        self.assertNotIn("Noted", body)

    def test_sorts_tuna_desktop_changes_and_counts_the_rest(self):
        body = self.body()
        self.assertIn(f"- **runa:** A new dock ([#7]({notes.DESKTOP_URL}/pull/7))", body)
        self.assertIn("### Faster\n\n- Faster start\n", body)
        self.assertIn("thanks `@someone`", body)
        self.assertNotIn("Only a test", body)
        self.assertIn("2 more changes", body)

    def publish(self, revision, released=()):
        info = {"Labels": {"org.opencontainers.image.revision": revision},
                "Created": "2026-12-30T13:16:14Z", "Digest": "sha256:0"}
        older = {"Labels": {"org.opencontainers.image.revision": self.old}}
        out = io.StringIO()
        with mock.patch.object(notes, "dated_images", return_value=["testing-20261229"]), \
             mock.patch.object(notes, "release_tags", return_value=list(released)), \
             mock.patch.object(notes, "inspect",
                               side_effect=lambda ref: older if ref.endswith("29") else info), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            notes.publish(self.ohio.path, self.desktop.path, "testing", None, True)
        return out.getvalue()

    def test_first_release_compares_with_the_previous_dated_image(self):
        out = self.publish(self.new)
        self.assertIn(f"===== testing-20261230-{self.new[:7]}", out)
        self.assertIn(f"Changes since [`{self.old[:9]}`]", out)

    def test_later_release_compares_with_the_nearest_release(self):
        self.ohio.git("tag", "testing-20261229-a", self.old)
        self.ohio.git("tag", "testing-20261229-b", self.noted)
        out = self.publish(self.new, ["testing-20261229-a", "testing-20261229-b"])
        self.assertIn(f"Changes since [`{self.noted[:9]}`]", out)

    def test_released_commit_is_not_released_again(self):
        self.ohio.git("tag", "testing-20261230-x", self.new)
        self.assertEqual(self.publish(self.new, ["testing-20261230-x"]), "")

    def test_a_tag_without_a_release_is_ignored(self):
        self.ohio.git("tag", "testing-20261201", self.noted)
        self.assertIn(f"Changes since [`{self.old[:9]}`]", self.publish(self.new))


if __name__ == "__main__":
    unittest.main()
