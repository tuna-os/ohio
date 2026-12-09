kind: manual

# Keep oo7-daemon out of root's user manager.
#
# WHY:
# sudo, pkexec and run0 open a logind session for root, which starts
# user@0.service. Anything that pulls oo7-daemon.service into every user
# manager's default.target (a `systemctl --global enable oo7-daemon`, which
# its [Install] WantedBy=default.target allows) then starts it there too.
# As uid 0 the daemon sees a full capability set and drops to its own uid
# with setgroups()/setresuid(), which the unit's PrivateUsers=yes user
# namespace refuses:
#
#   oo7_daemon: Capability error Operation not permitted (os error 1)
#
# Restart=on-failure retries it until start-limit-hit, five failures per
# root session. root has no graphical session and no login keyring, so the
# daemon has nothing to serve there. Real users, the greeter and
# gnome-initial-setup are unaffected: the condition only excludes uid 0.
#
# Exit condition: drop this element once oo7's own oo7-daemon.service skips
# or survives uid 0 (linux-credentials/oo7, server/src/capability.rs and
# server/data/oo7-daemon.service.in).

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    install -Dm644 /dev/null "%{install-root}%{indep-libdir}/systemd/user/oo7-daemon.service.d/10-no-root.conf"
    cat > "%{install-root}%{indep-libdir}/systemd/user/oo7-daemon.service.d/10-no-root.conf" <<'EOF'
    # oo7-daemon cannot run in root's user manager; see
    # elements/bluefin/oo7-daemon-no-root.bst in tuna-os/ohio.
    [Unit]
    ConditionUser=!root
    EOF
