# shellcheck shell=bash
# neofetch runs fastfetch, as on TunaOS. There is no `fastfetch` alias: plain
# fastfetch reads ~/.config/fastfetch first, then Ohio's
# /etc/xdg/fastfetch/config.jsonc. An alias with --config would hide a user's
# own config (tuna/branding.bst removes common's ublue-fastfetch aliases).
alias neofetch='fastfetch'
alias neowofetch='fastfetch'
