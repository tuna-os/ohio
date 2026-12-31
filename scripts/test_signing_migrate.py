"""A carried-over policy.json still ends up requiring Ohio's signature (#579)."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "files/tuna/signing-migrate/ohio-signing-migrate"

loader = importlib.machinery.SourceFileLoader("ohio_signing_migrate", str(SCRIPT))
migrate = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
sys.modules[loader.name] = migrate
loader.exec_module(migrate)

OLD_POLICY = {
    "default": [{"type": "reject"}],
    "transports": {"docker": {
        "ghcr.io/ublue-os": [{"type": "sigstoreSigned", "keyPath": "/k"}],
        "": [{"type": "insecureAcceptAnything"}],
    }},
}


class SigningMigrate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write(migrate.KEY_PATH, "key")
        self.write(migrate.REGISTRIES_PATH, (ROOT / "files/tuna/signing/tuna-os.yaml").read_text())
        self.write(migrate.POLICY_PATH, json.dumps(OLD_POLICY))

    def write(self, path, text):
        target = self.root / path.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def policy(self):
        return json.loads((self.root / migrate.POLICY_PATH.lstrip("/")).read_text())

    def run_tool(self, command):
        return migrate.main([command, "--root", str(self.root)])

    def test_adds_only_the_missing_scopes(self):
        self.assertEqual(self.run_tool("check"), 1)
        self.run_tool("boot")
        docker = self.policy()["transports"]["docker"]
        for repository in migrate.REPOSITORIES:
            self.assertEqual(docker.pop(repository), migrate.scope())
        self.assertEqual(docker, OLD_POLICY["transports"]["docker"])
        self.assertEqual(self.run_tool("check"), 0)

    def test_scope_matches_the_one_the_image_ships(self):
        patch = (ROOT / "patches/common/0007-policy-tuna-os-ohio-sigstore.patch").read_text()
        added = "\n".join(line[1:] for line in patch.splitlines()
                          if line.startswith("+") and not line.startswith("+++"))
        shipped = json.loads("{" + added.rstrip().rstrip(",") + "}")
        self.assertEqual(shipped, {r: migrate.scope() for r in migrate.REPOSITORIES})

    def test_leaves_a_covering_scope_alone(self):
        policy = json.loads(json.dumps(OLD_POLICY))
        policy["transports"]["docker"]["ghcr.io/tuna-os"] = [{"type": "reject"}]
        self.write(migrate.POLICY_PATH, json.dumps(policy))
        self.run_tool("boot")
        self.assertEqual(self.policy(), policy)

    def test_writes_nothing_without_the_key_or_registry_file(self):
        for path in (migrate.KEY_PATH, migrate.REGISTRIES_PATH):
            target = self.root / path.lstrip("/")
            saved = target.read_text()
            target.unlink()
            self.run_tool("boot")
            self.assertEqual(self.policy(), OLD_POLICY)
            target.write_text(saved)

    def test_rollback_is_respected_on_the_next_boot(self):
        self.run_tool("boot")
        self.run_tool("rollback")
        self.run_tool("boot")
        self.assertEqual(self.policy(), OLD_POLICY)

    def test_element_is_in_the_image_and_enabled(self):
        self.assertIn("- tuna/signing-migrate.bst", (ROOT / "elements/bluefin/deps.bst").read_text())
        element = (ROOT / "elements/tuna/signing-migrate.bst").read_text()
        self.assertIn("multi-user.target.wants/ohio-signing-migrate.service", element)


if __name__ == "__main__":
    unittest.main()
