#!/usr/bin/env bash
# Decide whether a tesseract transcript of the desktop screenshot proves that
# fastfetch ran inside the installed session.
#
# From projectbluefin/utah iso/scripts/fastfetch-ocr-match.sh (Apache-2.0); see
# its header for the OCR failures behind each rule. Two independent tokens
# must be present, because either alone lies:
#
#   1. The sentinel echoed after fastfetch, matched as E2E<sep>FASTFETCH
#      (OCR routinely drops a line's first glyph).
#   2. A token only fastfetch's own body prints. Bluefin's config draws its
#      labels as Nerd Font glyphs, which OCR does not read, so the field values
#      count: the kernel line, the shell, the build date ("Forged on"), the
#      machine ("KVM/QEMU"), or Ohio's own OS name.
#
# Fallback: when the sentinel fragment is misread, accept the "FASTFETCH"
# suffix plus the kernel token plus a second body token.
set -euo pipefail

OCR_TEXT="${1:?path to the tesseract transcript is required}"

[[ -s "${OCR_TEXT}" ]] || exit 1

KERNEL='kernel|Linux[[:space:]]+[0-9]+\.[0-9]+'
BODY='Ohio|Wayland|bash [0-9]+\.[0-9]+|Forged on|KVM/QEMU|tuna'

if grep -qiE 'E2E[^A-Za-z0-9]?FASTFETCH' "${OCR_TEXT}" \
    && grep -qiE "${KERNEL}|${BODY}" "${OCR_TEXT}"; then
    exit 0
fi

grep -qiE 'FASTFETCH' "${OCR_TEXT}" || exit 1
grep -qiE "${KERNEL}" "${OCR_TEXT}" || exit 1
grep -qiE "${BODY}" "${OCR_TEXT}" || exit 1
