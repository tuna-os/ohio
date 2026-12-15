# Desktop entry launch-command check; staged only into OCI assembly sandboxes.
kind: import

sources:
  - kind: local
    path: scripts/check_desktop_entries.py

config:
  target: desktop-check-tool
