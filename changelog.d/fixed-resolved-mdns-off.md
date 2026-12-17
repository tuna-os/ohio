systemd-resolved no longer runs its own mDNS responder, so avahi-daemon is the only one and stops warning about a second mDNS stack at boot.
