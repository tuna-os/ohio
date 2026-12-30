# Desktop entry and sudoers checks; staged only into OCI assembly sandboxes.
kind: import

sources:
  - kind: local
    path: scripts/check_desktop_entries.py
  - kind: local
    path: scripts/check_sudoers.py

config:
  target: desktop-check-tool
