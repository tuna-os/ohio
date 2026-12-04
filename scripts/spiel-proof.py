#!/usr/bin/python3
"""Spiel speech proof, run on the installed system in the user's session.

Lists the voices Spiel finds on the session bus, requires one from each
provider the image ships (speech-provider-espeak and speech-provider-piper),
then speaks an English sentence without naming a voice, requires Spiel to
pick the default Piper voice for it, captures the audio it plays and
requires it to be non-silent.

    spiel-proof.py [--voice ID] [--raw OUT.raw] [--min-rms N]

Exits 0 on success and prints one SPIEL-PROOF line per check.
"""

from __future__ import annotations

import argparse
import array
import math
import sys

import gi

gi.require_version("Gst", "1.0")
gi.require_version("Spiel", "1.0")
from gi.repository import GLib, Gst, Spiel  # noqa: E402

PIPER = "ai.piper.Speech.Provider"
ESPEAK = "org.espeak.Speech.Provider"
RATE = 22050
TEXT = "Ohio speaks with Piper through Spiel."


def fail(message: str) -> None:
    print(f"SPIEL-PROOF FAIL: {message}", flush=True)
    sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice", default="en_US-ljspeech-high")
    parser.add_argument("--raw", default="/var/tmp/spiel-proof.raw")
    parser.add_argument("--min-rms", type=float, default=200.0)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()

    Gst.init(None)
    speaker = Spiel.Speaker.new_sync(None)

    # Providers are D-Bus activated and report their voices asynchronously:
    # wait until both have some, or give up after the timeout.
    def voices_by_provider() -> dict[str, list]:
        found: dict[str, list] = {}
        model = speaker.props.voices
        for i in range(model.get_n_items()):
            voice = model.get_item(i)
            found.setdefault(voice.props.provider.props.identifier, []).append(voice)
        return found

    context = GLib.MainContext.default()
    deadline = GLib.get_monotonic_time() + args.timeout * 1_000_000
    while GLib.get_monotonic_time() < deadline:
        by_provider = voices_by_provider()
        if all(by_provider.get(p) for p in (ESPEAK, PIPER)):
            break
        while context.pending():
            context.iteration(False)
        GLib.usleep(200_000)
    by_provider = voices_by_provider()
    for provider, voices in sorted(by_provider.items()):
        for voice in voices:
            print(f"voice: {provider} {voice.props.identifier} {voice.props.name} "
                  f"{','.join(voice.props.languages)}", flush=True)
    for provider in (ESPEAK, PIPER):
        if not by_provider.get(provider):
            fail(f"no voices from {provider} (providers: {sorted(by_provider)})")
        print(f"SPIEL-PROOF OK: {len(by_provider[provider])} voice(s) from {provider}", flush=True)

    if not any(v.props.identifier == args.voice for v in by_provider[PIPER]):
        fail(f"Piper voice {args.voice} not found")

    # Replace the speaker's audio sink with a file: raw mono S16LE at the
    # voice's rate, so the samples can be checked without a sound server.
    # A fakesink that plays in real time and hands each buffer to us: the
    # speaker keeps its sink prepared between utterances and flushes it,
    # which a buffering filesink does not survive.
    sink = Gst.parse_bin_from_description(
        "audioconvert ! audioresample ! "
        f"audio/x-raw,format=S16LE,channels=1,rate={RATE} ! "
        "fakesink name=capture sync=true signal-handoffs=true",
        True)
    captured = bytearray()
    sink.get_by_name("capture").connect(
        "handoff", lambda _sink, buffer, _pad: captured.extend(buffer.extract_dup(0, buffer.get_size())))
    speaker.props.sink = sink

    loop = GLib.MainLoop()
    outcome: dict[str, str] = {}

    def finished(_speaker, _utterance):
        outcome["result"] = "finished"
        loop.quit()

    def errored(_speaker, _utterance, error):
        outcome["result"] = f"error: {error.message if error else 'unknown'}"
        loop.quit()

    def timeout():
        outcome["result"] = f"timed out after {args.timeout}s"
        loop.quit()
        return False

    speaker.connect("utterance-finished", finished)
    speaker.connect("utterance-error", errored)
    GLib.timeout_add_seconds(args.timeout, timeout)
    # No voice named: Spiel picks one for the language, which Ohio's
    # language-voice-mapping default sends to the Piper voice.
    utterance = Spiel.Utterance(text=TEXT, language="en-US")
    speaker.speak(utterance)
    chosen = utterance.props.voice
    if chosen is None:
        fail("Spiel chose no voice for an en-US utterance")
    chosen_id = f"{chosen.props.provider.props.identifier} {chosen.props.identifier}"
    if chosen_id != f"{PIPER} {args.voice}":
        fail(f"Spiel chose {chosen_id} for en-US, not {PIPER} {args.voice}")
    print(f"SPIEL-PROOF OK: Spiel's default English voice is {chosen_id}", flush=True)
    loop.run()
    if outcome.get("result") != "finished":
        fail(f"speaking with {args.voice}: {outcome.get('result')}")

    data = bytes(captured)
    with open(args.raw, "wb") as raw:
        raw.write(data)
    samples = array.array("h")
    samples.frombytes(data[: len(data) // 2 * 2])
    if not samples:
        fail(f"no audio captured in {args.raw}")
    rms = math.sqrt(sum(s * s for s in samples) / len(samples))
    peak = max(abs(s) for s in samples)
    seconds = len(samples) / RATE
    print(f"captured {len(samples)} samples ({seconds:.2f}s), rms {rms:.1f}, peak {peak}", flush=True)
    if seconds < 0.5 or rms < args.min_rms:
        fail(f"captured audio is silent or too short (rms {rms:.1f} < {args.min_rms}, {seconds:.2f}s)")
    print(f"SPIEL-PROOF OK: {args.voice} spoke {seconds:.2f}s of audio, rms {rms:.1f}", flush=True)


if __name__ == "__main__":
    main()
