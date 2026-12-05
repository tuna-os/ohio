#!/usr/bin/python3
"""Orca-on-Spiel proof, run on the installed system in the user's session.

Drives the installed Orca's Spiel backend in-process, as Orca's own Spiel
integration tests do, with the synthesizer Ohio's defaults give it:

1. Key echo: a typed key is spoken through speech-provider-espeak, and the
   captured audio is not silent. Prints the time from the request to the
   first audio.
2. Say All: a paragraph is read with word progress reported to Orca from
   SSML marks (the voice must advertise marks, and libspiel must deliver
   their names), ending with a completed report.

    orca-spiel-proof.py [--raw OUT.raw]

Exits 0 on success and prints one ORCA-SPIEL-PROOF line per check.
"""

from __future__ import annotations

import argparse
import array
import math
import sys
import time

import gi

gi.require_version("Gst", "1.0")
gi.require_version("Spiel", "1.0")
from gi.repository import GLib, Gst, Spiel  # noqa: E402

ESPEAK = "org.espeak.Speech.Provider"
RATE = 22050
PARAGRAPH = "One two three four five. Six seven eight."


def fail(message: str) -> None:
    print(f"ORCA-SPIEL-PROOF FAIL: {message}", flush=True)
    sys.exit(1)


def ok(message: str) -> None:
    print(f"ORCA-SPIEL-PROOF OK: {message}", flush=True)


def wait_for(predicate, timeout: float):
    context = GLib.MainContext.default()
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        while context.pending():
            context.iteration(False)
        if result := predicate():
            return result
        time.sleep(0.005)
    return predicate()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", default="/var/tmp/orca-key-echo.raw")
    parser.add_argument("--min-rms", type=float, default=100.0)
    args = parser.parse_args()

    Gst.init(None)

    # Orca's own settings lookup, which is what decides the speech system:
    # Ohio's defaults are in the dconf distro database, and Orca reads them
    # only through patches/orca/0013 (administrator defaults).
    from orca import speech_manager  # pylint: disable=import-outside-toplevel

    manager = speech_manager.get_manager()
    factory = manager.get_speech_server_factory()
    synthesizer = manager._get_setting(manager.KEY_SYNTHESIZER, "s", "")  # pylint: disable=protected-access
    print(f"Orca speech-server-factory={factory!r} synthesizer={synthesizer!r}", flush=True)
    if factory != "spiel":
        fail(f"Orca's speech system is {factory!r}, not Spiel")
    if synthesizer != ESPEAK:
        fail(f"Orca's synthesizer is {synthesizer!r}, not {ESPEAK}")
    ok("Orca defaults to Spiel with the eSpeak NG provider")

    from orca import spiel  # pylint: disable=import-outside-toplevel
    from orca.acss import ACSS  # pylint: disable=import-outside-toplevel
    from orca.speechserver import SayAllContext  # pylint: disable=import-outside-toplevel

    server = spiel.SpeechServer.get_speech_server()
    if server is None:
        fail("Orca's Spiel backend gave no speech server")
    # As Orca's speech manager does with the synthesizer setting.
    wait_for(lambda: synthesizer in spiel.SpeechServer._active_providers, 30)
    server.set_output_module(synthesizer)
    if server.get_output_module() != ESPEAK:
        fail(f"the backend uses {server.get_output_module()!r}, not {ESPEAK}")
    speaker = spiel.SpeechServer.DEFAULT_SPEAKER

    # Capture what the speaker plays: raw mono S16LE.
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

    events: list[tuple[str, object, float]] = []

    def record(name):
        def handler(_speaker, utterance, *rest):
            events.append((name, utterance, time.monotonic(), *rest))
        return handler

    for signal in ("utterance-started", "utterance-finished", "utterance-error",
                   "utterance-canceled"):
        speaker.connect(signal, record(signal))
    marks: list[str] = []
    speaker.connect("mark-reached", lambda _s, _u, name: marks.append(name))

    # 1. Key echo, as Orca speaks a typed character.
    start = time.monotonic()
    server.speak_character("k", ACSS({}))
    done = wait_for(lambda: [e for e in events if e[0] != "utterance-started"], 15)
    if not done or done[0][0] != "utterance-finished":
        fail(f"key echo did not finish: {done}")
    utterance = done[0][1]
    provider = utterance.props.voice.props.provider.props.well_known_name
    started = next((e[2] for e in events if e[0] == "utterance-started"), None)
    if provider != ESPEAK:
        fail(f"key echo was spoken by {provider}, not {ESPEAK}")
    latency = f"{(started - start) * 1000:.0f} ms to start" if started else "no start signal"
    ok(f"key echo spoken by {provider} with voice {utterance.props.voice.props.name} ({latency})")

    data = bytes(captured)
    with open(args.raw, "wb") as raw:
        raw.write(data)
    samples = array.array("h")
    samples.frombytes(data[: len(data) // 2 * 2])
    rms = math.sqrt(sum(s * s for s in samples) / len(samples)) if samples else 0.0
    print(f"key echo audio: {len(samples)} samples, rms {rms:.1f}", flush=True)
    if rms < args.min_rms:
        fail(f"key echo audio is silent (rms {rms:.1f})")
    ok("key echo audio is not silent")
    speaker.props.sink = Gst.ElementFactory.make("fakesink")
    speaker.props.sink.props.sync = True

    # 2. Say All with word progress from marks.
    voice = server._get_voice(None)  # pylint: disable=protected-access
    if voice is None or not voice.props.features & Spiel.VoiceFeature.EVENTS_SSML_MARK:
        fail(f"voice {voice and voice.props.name} does not advertise SSML marks")
    reports: list[tuple[int, int, int | None]] = []

    def progress(context, progress_type):
        reports.append((progress_type, context.current_offset, context.current_end_offset))

    marks.clear()
    contexts = [SayAllContext(None, PARAGRAPH, 0, len(PARAGRAPH))]
    server.say_all(iter((context, ACSS({})) for context in contexts), progress)
    wait_for(lambda: any(r[0] != SayAllContext.PROGRESS for r in reports), 30)
    words = [PARAGRAPH[s:e] for kind, s, e in reports
             if kind == SayAllContext.PROGRESS and e is not None]
    print(f"Say All marks: {marks}", flush=True)
    print(f"Say All word progress: {words}", flush=True)
    final = [r for r in reports if r[0] != SayAllContext.PROGRESS]
    if not final or final[-1][0] != SayAllContext.COMPLETED:
        fail(f"Say All did not complete: {reports}")
    if not marks or not all(marks):
        fail(f"no named marks reached libspiel: {marks}")
    # Progress must follow the text in order. eSpeak NG reports no mark for
    # the first word of a second sentence ("Six"), so allow one word missing.
    expected = PARAGRAPH.replace(".", "").split()
    got = [w.strip(".") for w in words]
    position = 0
    for word in got:
        if word not in expected[position:]:
            fail(f"Say All word progress {words} does not follow the text {expected}")
        position = expected.index(word, position) + 1
    missing = [w for w in expected if w not in got]
    if len(got) < len(expected) - 1 or got[0] != expected[0] or got[-1] != expected[-1]:
        fail(f"Say All word progress {words} misses too much of {expected}")
    note = f" (no mark for: {', '.join(missing)})" if missing else ""
    ok(f"Say All reported {len(words)} of {len(expected)} words from {len(marks)} named marks, "
       f"then completed{note}")


if __name__ == "__main__":
    main()
