#!/usr/bin/env bash
# Run scripts/check-x13s-image.py on an image in podman's storage. Run as root,
# or inside `podman unshare`. Needs free space for the unpacked image.
#
# Usage: scripts/x13s-check.sh <image>
set -euo pipefail

image=${1:?usage: $0 <image>}
repo=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d -p "${TMPDIR:-/var/tmp}")
trap 'rm -rf "$work"' EXIT
podman save -q --format oci-dir -o "$work/image" "$image"
python3 -I "$repo/scripts/check-x13s-image.py" "$work/image"
