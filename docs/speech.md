# Speech synthesis

Ohio's text-to-speech is built on [Spiel](https://project-spiel.org/):
`libspiel` finds speech providers on the session bus, and each provider is a
D-Bus service for one engine. The providers ship in the image as system
packages, not Flatpaks, and dbus starts them when a client first asks for
voices. Speech Dispatcher is unchanged, so `spd-say` and its other clients
still speak through espeak-ng.

## What ships

| Component | Element | Version | Licence |
|---|---|---|---|
| libspiel, the client library and the `spiel` command | `elements/tuna/spiel/libspiel.bst` | `SPIEL_1_0_4` | LGPL-2.1-or-later |
| libspeechprovider, the provider library and D-Bus interface | `elements/tuna/spiel/libspeechprovider.bst` | `main` at 54b6013 (1.0.3 plus fixes) | LGPL-2.1-or-later |
| eSpeak NG provider (`org.espeak.Speech.Provider`), on the image's espeak-ng 1.52.0 | `elements/tuna/spiel/speech-provider-espeak.bst` | `main` at 02b4149 | GPL-3.0-or-later |
| Piper provider (`ai.piper.Speech.Provider`) | `elements/tuna/spiel/speech-provider-piper.bst` | `main` at 1455df9 | GPL-3.0-or-later |
| ONNX Runtime, linked into the Piper provider | same element | 1.17.3 (pyke static build) | MIT, third-party notices in `/usr/share/licenses/speech-provider-piper/onnxruntime/` |
| eSpeak NG phonemizer for Piper, linked into the provider with its own data | same element | 212928b (the commit piper1-gpl v1.9.0 builds) | GPL-3.0-or-later |
| Default English voice `en_US-ljspeech-high` | `elements/tuna/spiel/piper-voice-en-us-ljspeech-high.bst` | rhasspy/piper-voices at 9642c3d | Public domain (see below) |
| Orca, built with its Spiel backend and the Spiel-parity patches from [tuna-os/orca-spiel](https://github.com/tuna-os/orca-spiel) (`patches/orca/`) | `elements/tuna/orca.bst` | `gnome-51` at 33422734 (51.2 + 2) | LGPL-2.1-or-later |

Every source is a pinned BuildStream source with a checksum or a commit. The
voice is never downloaded at runtime.

### The default voice and its licence

`en_US-ljspeech-high` is a US English female voice at Piper's highest quality
tier (22.05 kHz). It was trained from scratch on the
[LJ Speech dataset](https://keithito.com/LJ-Speech-Dataset/), which is public
domain, so no restricted dataset is anywhere in its training chain. Many Piper
voices are fine-tuned from the lessac voice, whose dataset is licensed for
research only; piper1-gpl's
[voice licensing](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md)
and [commercial use](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md)
pages explain how to check a voice, and list this one among the voices with a
permissive chain. The voice's `MODEL_CARD`, the only record of its licence, is
installed beside it in `/usr/share/piper/voices/en_US-ljspeech-high/`.

## Defaults

- **Spiel**: English utterances that name no voice use the Piper voice
  (`language-voice-mapping` in `org.monotonous.libspiel`, set by
  `elements/tuna/spiel/spiel-defaults.bst`). Other languages use libspiel's
  fallback, an eSpeak NG voice.
- **Orca**: still Speech Dispatcher with espeak-ng. Orca's Spiel backend
  carries the Spiel-parity patches (the utterance language, Say All
  progress, pitch range, punctuation and capitalization styles, synthesizer
  names, voice choice by language) but is still experimental, and the
  default moves to Spiel only after it is proven.
- **Speech Dispatcher**: stock, with espeak-ng as its module.

Try it from a terminal in a session:

```sh
spiel --list-providers
spiel --list-voices
spiel "Hello from Ohio"                                   # English: the Piper voice
spiel -p org.espeak.Speech.Provider -v adam "Hello from eSpeak"
```

To choose your own defaults, edit the libspiel keys with `gsettings` or
dconf-editor, for example (eSpeak NG's voices are variants that speak every
language it supports; `spiel --list-voices` shows their identifiers):

```sh
gsettings set org.monotonous.libspiel language-voice-mapping \
  "{'en': ('ai.piper.Speech.Provider', 'en_US-ljspeech-high'), 'de': ('org.espeak.Speech.Provider', 'adam')}"
```

## Switching Orca to Spiel

For one session:

```sh
orca --replace --speech-system=spiel
```

To keep it, open Orca's Preferences (Orca+Space), and on the Speech page set
**Speech system** to Spiel. Each Spiel provider then appears as a synthesizer,
and its voices in the voice list. To switch back:

```sh
orca --replace --speech-system=speechdispatcherfactory
```

Piper voices take noticeably longer than espeak-ng to start speaking, which
matters for key echo and fast reading. A screen reader user may prefer an
eSpeak NG voice through Spiel, or Speech Dispatcher.

## Adding voices

The built-in Piper provider reads voices only from
`/usr/share/piper/voices`, which is part of the read-only image. Until the
provider can read voices from a writable directory, add voices with
Spiel's Flatpaks, as the [Spiel install guide](https://project-spiel.org/install.html)
describes:

```sh
flatpak remote-add --user spiel https://project-spiel.org/flatpaks/spiel-repo.flatpakrepo
flatpak install --user spiel ai.piper.Speech.Provider
flatpak install --user spiel ai.piper.Speech.Provider.Voice.de_DE-thorsten-medium
```

The [Spiel Installer](https://project-spiel.org/flatpaks/spiel-installer.flatpakref)
app (`org.project_spiel.SpielInstaller`) browses and installs voices by
language. The Flatpak provider uses the same bus name as the built-in one,
and Flatpak's exported D-Bus services come first in the session's search
path, so once it is installed it replaces the built-in provider and lists its
own voices only. Install `ai.piper.Speech.Provider.Voice.en_US-ljspeech-high`
from the same repository to keep the default voice.

Before adding a voice, read its `MODEL_CARD` on
[Hugging Face](https://huggingface.co/rhasspy/piper-voices) and follow its
training chain as piper1-gpl's licensing page describes: many voices are not
licensed for commercial use.

Shipping another voice in the image takes a new element like
`piper-voice-en-us-ljspeech-high.bst`: three pinned `remote` sources (the
`.onnx`, the `.onnx.json` and the `MODEL_CARD`) from one piper-voices
revision, installed to `%{datadir}/piper/voices/<voice>/`.

## Maintenance

- `scripts/update_sources.py` tracks libspiel, libspeechprovider and both
  providers (cargo2 crates are re-tracked from `Cargo.lock`). The voice is
  pinned on purpose: a new revision changes what users hear and its licence
  chain must be checked again.
- `elements/tuna/orca.bst` overrides gnome-build-meta's `core/orca.bst`
  with Orca's `gnome-51` branch and `patches/orca/`, a copy of
  tuna-os/orca-spiel's `patches/gnome-51/` (they need the git tree, not the
  release tarball). Source tracking follows the branch and fails if a patch
  stops applying. When gnome-build-meta moves to a new GNOME series, move the
  element's `track` and take the matching series from orca-spiel.
- libspiel must stay at 1.0.2 or later (the first release that passes the
  utterance language to providers). `libspiel.bst` and
  `speech-provider-espeak.bst` are written to be repointed at the tuna-os
  forks (`tuna-os/libspiel`, `tuna-os/speech-provider-espeak`) once those
  have release tags; each element says how.
- The Piper provider's build patches two vendored crates of sonata, its
  synthesis library (see the element). A provider ported to libpiper
  (piper1-gpl) replaces `speech-provider-piper.bst` in place.
- `elements/tuna/spiel/spiel.bst` reserves the place for a Speech Dispatcher
  output module that forwards Speech Dispatcher clients to Spiel.

## How CI proves it

The plain-install e2e ([test-plain-install](../.github/workflows/test-plain-install.yml),
step "Speech proof") runs `scripts/spiel-tts-proof.sh` on the installed
system in the logged-in Tuna session:

1. `scripts/spiel-proof.py` requires voices from both providers, requires
   Spiel to pick `en_US-ljspeech-high` for an English utterance, speaks it into
   a file sink and fails on silence. The audio is in the
   `plain-e2e-speech-*` artifact as `spiel-piper.wav`.
2. Orca's default speech system must still be Speech Dispatcher, and
   `orca --speech-system spiel` must start with the Spiel backend and no
   errors.

Locally, after `just plain-test-qemu ohio` with `DESKTOP_PROOF=1`, run
`just plain-speech-proof ohio`.
