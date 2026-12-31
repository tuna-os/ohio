kind: manual
description: |
  OpenPrinting's ipp-usb daemon: exposes IPP-over-USB devices on localhost as driverless IPP printers and eSCL
  scanners, announced through avahi. Upstream's udev rule starts the service when such a device is plugged in.
  The unit runs /sbin/ipp-usb, which merged-usr resolves to %{bindir}.

sources:
# The release tree vendors its only Go dependency, goipp.
- kind: git_repo
  url: github:OpenPrinting/ipp-usb.git
  track: '[0-9]*'
  ref: 0.9.34-0-g057c7ac8739e557d12796378f3c180136cb3e274

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- freedesktop-sdk.bst:components/go.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/avahi-libs.bst
- freedesktop-sdk.bst:components/libusb.bst

variables:
  strip-binaries: ""

environment:
  GOROOT: "%{libdir}/go"
  GOARCH: "%{go-arch}"
  GOPROXY: "off"
  GOTOOLCHAIN: "local"
  CGO_ENABLED: "1"

config:
  build-commands:
  - go build -mod=vendor -trimpath -buildvcs=false -tags nethttpomithttp2 -ldflags "-s -w"

  install-commands:
  - |
    install -Dm755 ipp-usb "%{install-root}%{bindir}/ipp-usb"
    install -Dm644 systemd-udev/71-ipp-usb.rules "%{install-root}%{indep-libdir}/udev/rules.d/71-ipp-usb.rules"
    install -Dm644 systemd-udev/ipp-usb.service "%{install-root}%{indep-libdir}/systemd/system/ipp-usb.service"
  - |
    install -Dm644 ipp-usb.conf "%{install-root}%{sysconfdir}/ipp-usb/ipp-usb.conf"
    install -Dm644 -t "%{install-root}%{datadir}/ipp-usb/quirks" ipp-usb-quirks/*
    install -Dm644 ipp-usb.8 "%{install-root}%{mandir}/man8/ipp-usb.8"
  - |
    install -Dm644 LICENSE "%{install-root}%{datadir}/licenses/ipp-usb/LICENSE"
    install -Dm644 vendor/github.com/OpenPrinting/goipp/LICENSE \
      "%{install-root}%{datadir}/licenses/ipp-usb/LICENSE.goipp"
  - |
    %{install-extra}
