The image no longer installs `/etc/pam.d/gdm-pin`. GDM dropped its PIN service in 41.3, and the file loaded `pam_pin.so`, which no package provides, so `ohio-pam-migrate` reported it on every system.
