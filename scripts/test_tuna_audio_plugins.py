"""The sound plugins that tuna/tuna-desktop.bst installs for Runa.

Runs the element's own install step over a stand-in source tree.
"""

import re
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ELEMENT = Path(__file__).resolve().parents[1] / "elements/tuna/tuna-desktop.bst"
AUDIO = "usr/libexec/tuna-audio"


def install_step(text: str) -> str:
    steps = [
        step
        for step in re.split(r"^  - ", text.split("  install-commands:\n")[1], flags=re.M)
        if "libtuna_mic_dsp.so" in step
    ]
    assert len(steps) == 1, "one install step handles the sound plugins"
    return textwrap.dedent(steps[0].removeprefix("|\n"))


class TunaAudioPluginTests(unittest.TestCase):
    def install(self, plugins: list[str]) -> list[str]:
        text = ELEMENT.read_text()
        model = re.search(
            r"- kind: remote\n  url: github-raw:ceva-ip/DPDFNet/.*\n  ref: [0-9a-f]{64}\n"
            r"  filename: (.*)\n  directory: (.*)\n",
            text,
        )
        self.assertIsNotNone(model)
        filename, directory = model.groups()
        with tempfile.TemporaryDirectory() as temp:
            source, root = Path(temp, "source"), Path(temp, "root")
            for path in [f"{directory}/{filename}"] + [f"target/release/{p}" for p in plugins]:
                (source / path).parent.mkdir(parents=True, exist_ok=True)
                (source / path).write_text(path)
            # Stands in for tuna-desktop's script, without its checksum.
            script = source / "scripts/tuna-mic-model"
            script.parent.mkdir()
            script.write_text('#!/bin/sh\nset -e\ncp "$TUNA_MIC_MODEL_SRC/dpdfnet2_48khz_hr.f32" "$1/"\n')
            script.chmod(0o755)
            step = install_step(text).replace("%{install-root}", str(root)).replace("%{prefix}", "/usr")
            subprocess.run(["sh", "-e", "-c", step], cwd=source, check=True)
            return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())

    def test_both_plugins_and_the_model_land_in_one_directory(self):
        self.assertEqual(
            self.install(["libtuna_speaker_dsp.so", "libtuna_mic_dsp.so"]),
            [
                f"{AUDIO}/dpdfnet2_48khz_hr.f32",
                f"{AUDIO}/libtuna_mic_dsp.so",
                f"{AUDIO}/libtuna_speaker_dsp.so",
            ],
        )

    def test_a_source_without_the_plugins_still_installs(self):
        self.assertEqual(self.install([]), [])


if __name__ == "__main__":
    unittest.main()
