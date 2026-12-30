# ThinkPad X13s installer (experimental)

The [x13s-installer](../.github/workflows/x13s-installer.yml) workflow makes
`ohio-x13s-installer.iso`, kept as the run artifact `ohio-x13s-installer`.
It is unsigned and no X13s has booted it yet.

1. In the firmware setup, turn Secure Boot off. If there is a "Linux" boot
   option, turn it on.
2. Write the ISO to a USB stick of 16 GB or more. This erases the stick:

   ```sh
   sudo dd if=ohio-x13s-installer.iso of=/dev/sdX bs=4M status=progress oflag=sync
   ```

3. Keep the charger plugged in, boot from the stick (F12) and follow the
   installer. It works offline. Installing erases the disk you pick, Windows
   included. Choose a passphrase rather than TPM unlock.

In the live session the audio DSP is off, because loading it resets USB. Sound
and battery status are missing there; the installed system loads it.

The installed system updates from `ghcr.io/tuna-os/ohio-x13s:installer`, which
changes only when the workflow runs again.
