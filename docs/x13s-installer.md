# ThinkPad X13s installer (experimental)

The [x13s-installer](../.github/workflows/x13s-installer.yml) workflow makes
`ohio-x13s-installer.iso`. It installs it in an arm64 VM and, if that passes,
publishes it to GHCR. It is unsigned and no X13s has booted it yet.

Download it with [oras](https://oras.land/docs/installation), no sign-in needed
(about 9 GB):

```sh
oras pull ghcr.io/tuna-os/ohio-x13s:installer-iso
sha256sum -c ohio-x13s-installer.iso.sha256
```

1. In the firmware setup, turn Secure Boot off. If there is a "Linux" boot
   option, turn it on.
2. Write the ISO to a USB stick of 16 GB or more. This erases the stick:

   ```sh
   sudo dd if=ohio-x13s-installer.iso of=/dev/sdX bs=4M status=progress oflag=sync
   ```

3. Keep the charger plugged in, boot from the stick (F12) and follow the
   installer. It works offline. Installing erases the disk you pick, Windows
   included. Linux has no TPM device on this laptop, so the installer does not
   offer TPM unlock and an encrypted disk uses a passphrase.

In the live session the audio DSP is off, because loading it resets USB. Sound
and battery status are missing there; the installed system loads it.

The Bluetooth chip has no address of its own, so the image derives one from the
machine ID at startup. To use another, such as the one Windows shows, write it to
`/etc/x13s/bt-address.conf` and restart.

The installed system updates from `ghcr.io/tuna-os/ohio-x13s:installer`. The
workflow moves that tag only after the ISO made from the same image has passed
the VM test. Until then the image is `:installer-candidate`.

## Checking the image

`scripts/check-x13s-image.py` reads a built image and checks the kernel options,
the device tree inside the kernel, the drivers and firmware in the initramfs, the
laptop's other firmware and the kernel arguments. The installer workflow runs it
before it pushes anything, and
[x13s-image](../.github/workflows/x13s-image.yml) runs it on pull requests
without publishing. A pass says what is in the image, not that a laptop boots it.

```sh
sudo scripts/x13s-image.sh ghcr.io/tuna-os/ohio:aarch64-experimental localhost/ohio-x13s:check
sudo scripts/x13s-check.sh localhost/ohio-x13s:check
```
