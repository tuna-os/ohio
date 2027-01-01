#!/usr/bin/python3
"""Print what an app said to the session save and restore services, and what
they answered, from `busctl --user --json=short monitor` on stdin: one line a
message, for scripts/session-restore-proof.sh's failure output.
"""
import json
import sys

INTERFACES = (
    "org.freedesktop.host.portal.Registry",
    "org.freedesktop.portal.SaveRestore",
    "org.freedesktop.impl.portal.SaveRestore",
)
METHODS = ("RegisterRestore", "UnregisterRestore")


def lines(stream):
    asked = {}
    for text in stream:
        try:
            message = json.loads(text)
        except ValueError:
            continue
        if not isinstance(message, dict):
            continue
        kind = message.get("type")
        data = (message.get("payload") or {}).get("data")
        if kind in ("method_call", "signal"):
            name = f"{message.get('interface')}.{message.get('member')}"
            about_version = message.get("member") == "Get" and data and data[0] in INTERFACES
            if message.get("interface") not in INTERFACES and message.get("member") not in METHODS and not about_version:
                continue
            if kind == "method_call":
                asked[(message.get("sender"), message.get("cookie"))] = name
            yield f"{message.get('sender')} {kind} {name} {json.dumps(data)}"
        elif kind in ("method_return", "error"):
            name = asked.pop((message.get("destination"), message.get("reply_cookie")), None)
            if name:
                error = f" {message.get('error_name')}" if kind == "error" else ""
                yield f"{message.get('destination')} {kind} {name}{error} {json.dumps(data)}"


if __name__ == "__main__":
    for line in lines(sys.stdin):
        print(line)
