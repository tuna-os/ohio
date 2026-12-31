# vim: set ft=make :
# These are convenience shortcuts, they should not be specific to a desktop, aimed to be rather generic things for both Aurora and Bluefin

# Boot into this device's BIOS/UEFI screen
bios:
    #!/usr/bin/bash
    if [ ! -d /sys/firmware/efi ]; then
      echo "Rebooting to legacy BIOS from OS is not supported."
      exit 1
    fi

    if gum confirm "Reboot into BIOS?" ; then
      systemctl reboot --firmware-setup
    fi

# Toggle display of the user-motd in terminal
toggle-user-motd:
    #!/usr/bin/bash
    if [ -e "${HOME}/.config/no-show-user-motd" ] ; then
      if gum confirm "Would you like to enable the MOTD?" ; then
        rm -f "${HOME}/.config/no-show-user-motd"
        gum style --foreground 82 "✓ MOTD will now be shown on login."
        exit 0
      fi
    fi
    if gum confirm "Would you like to disable the MOTD?" ; then
      mkdir -p "${HOME}/.config"
      touch "${HOME}/.config/no-show-user-motd"
      gum style --foreground 245 "MOTD hidden. Run 'ujust toggle-user-motd' to bring it back."
      exit 0
    fi

# Toggle switching between Gaming Mode and the desktop without a password
toggle-session-switch:
    #!/usr/bin/bash
    RULE=/etc/polkit-1/rules.d/50-dakota-session-switch.rules
    if [ ! -x /usr/libexec/dakota-session-switch ]; then
      echo "Session switching is only part of the gaming images." >&2
      exit 1
    fi
    if [ ! -t 0 ]; then
      echo "Interactive terminal required" >&2
      exit 1
    fi
    if sudo test -e "$RULE" ; then
      if gum confirm "Passwordless session switching is on. Turn it off?" ; then
        sudo rm -f "$RULE"
        gum style --foreground 245 "Off. Switching between Gaming Mode and the desktop now stops at the login screen."
      fi
      exit 0
    fi
    gum style --foreground 214 \
      "When this is on, Switch to Desktop in Steam and Return to Gaming Mode on the" \
      "desktop move between the two sessions without asking for your password." \
      "Anyone using this computer while it is in Gaming Mode can then reach your" \
      "desktop. Your keyring stays locked until you enter your password." \
      "The first login after a boot still asks for your password."
    if gum confirm "Turn on passwordless session switching?" ; then
      printf '%s\n' \
        '// Written by `ujust toggle-session-switch`. Remove this file to turn' \
        '// passwordless session switching off.' \
        'polkit.addRule(function(action, subject) {' \
        '    if (action.id == "io.projectbluefin.dakota.session-switch" &&' \
        '        subject.local && subject.active) {' \
        '        return polkit.Result.YES;' \
        '    }' \
        '});' | sudo install -m 0644 /dev/stdin "$RULE"
      gum style --foreground 82 "✓ On. Run 'ujust toggle-session-switch' again to turn it off."
    fi
