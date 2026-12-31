#!/usr/bin/python3
"""Check that a built ohio-x13s image has what a ThinkPad X13s needs to boot.

    check-x13s-image.py <OCI layout directory>

The X13s counterpart of check-aurora-image.py, and it reads the layers with that
script's code. It looks for the kernel options and drivers, the device tree
inside the kernel, the drivers and firmware of files/x13s/initramfs.list in the
initramfs, the laptop's other firmware and the kernel arguments. It does not
boot anything: a pass is not evidence about the laptop. Needs python3 and, for
the initramfs, zstd.
"""
import importlib.util
import posixpath
import re
import struct
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INITRAMFS_LIST = ROOT / "files/x13s/initramfs.list"
BUILDER = ROOT / "scripts/x13s-image.sh"

_spec = importlib.util.spec_from_file_location("check_aurora_image", ROOT / "scripts/check-aurora-image.py")
aurora = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(aurora)

BOARD = b"lenovo,thinkpad-x13s"
DTB = "dtbs/qcom/sc8280xp-lenovo-thinkpad-x13s.dtb"
KARGS_FILE = "usr/lib/bootc/kargs.d/10-x13s.toml"
KARGS = [
    "arm64.nopauth", "clk_ignore_unused", "pd_ignore_unused",
    # No TPM Linux can use and no "persist" partition: do not wait for either.
    "systemd.tpm2_wait=0", "systemd.mask=tqftpserv-populate-readwrite.service",
]
# Copied into the image as they are.
COPIES = {
    "usr/share/libcamera/ipa/softisp/ov5675.yaml": ROOT / "files/x13s/ov5675.yaml",
    "usr/lib/modules-load.d/x13s-camera.conf": ROOT / "files/x13s/x13s-camera.conf",
    "usr/lib/udev/rules.d/70-x13s-camera.rules": ROOT / "files/x13s/70-x13s-camera.rules",
    "usr/lib/udev/rules.d/72-x13s-video-encoder.rules": ROOT / "files/x13s/72-x13s-video-encoder.rules",
    "usr/lib/udev/rules.d/90-x13s-nvme-wakeup.rules": ROOT / "files/x13s/90-x13s-nvme-wakeup.rules",
    "usr/lib/NetworkManager/conf.d/90-x13s-wifi.conf": ROOT / "files/x13s/90-x13s-wifi.conf",
    "usr/libexec/x13s-bt-address": ROOT / "files/x13s/bt-address.py",
    "usr/lib/systemd/system/x13s-bt-address.service": ROOT / "files/x13s/x13s-bt-address.service",
}
BT_UNIT = "usr/lib/systemd/system/x13s-bt-address.service"
BT_WANTS = "usr/lib/systemd/system/bluetooth.service.wants/x13s-bt-address.service"

# What tunaOS requires of its X13s images ([hardware.x13s.require] in its
# tunaos.toml): SoC, display, input, disk, USB-C, Wi-Fi, Bluetooth, sound and
# battery. SQUASHFS_ZSTD is for the live ISO.
OPTIONS = (
    "ARCH_QCOM", "ARM_QCOM_CPUFREQ_HW", "ATH11K_PCI", "BATTERY_QCOM_BATTMGR", "BLK_DEV_NVME",
    "BT_HCIUART_QCA", "DMABUF_HEAPS_SYSTEM", "DRM_MSM", "DRM_PANEL_EDP", "I2C_HID_OF", "I2C_QCOM_GENI",
    "PCIE_QCOM", "PHY_QCOM_QMP_COMBO", "PHY_QCOM_QMP_PCIE", "PINCTRL_SC8280XP", "QCOM_PMIC_GLINK",
    "QCOM_Q6V5_PAS", "QRTR", "RPMSG_QCOM_GLINK_SMEM", "SND_SOC_SC8280XP", "SQUASHFS_ZSTD",
    "TYPEC", "UCSI_PMIC_GLINK", "USB_DWC3",
)
# Loaded after the root filesystem is mounted, so not in initramfs.list.
FIRMWARE = (
    "ath11k/WCN6855/hw2.1/amss.bin", "ath11k/WCN6855/hw2.1/board-2.bin",
    "ath11k/WCN6855/hw2.1/m3.bin", "ath11k/WCN6855/hw2.1/regdb.bin",
    "qca/hpbtfw21.tlv", "qca/hpnv21.b8c", "qca/hpnv21g.b8c",
    "qcom/sc8280xp/LENOVO/21BX/audioreach-tplg.bin",
    "qcom/sc8280xp/LENOVO/21BX/qcslpi8280.mbn",
    "qcom/sc8280xp/LENOVO/21BX/qcvss8280.mbn",
)
SUFFIXES = ("", ".xz", ".zst")


def wanted(name):
    in_modules = name.startswith("usr/lib/modules/") and (
        posixpath.basename(name) in ("vmlinuz", "config", "initramfs.img", "modules.dep", "modules.builtin")
        or name.endswith("/" + DTB)
    )
    return in_modules or name == KARGS_FILE or name in COPIES


def pe_sections(data):
    """{name: contents} of a PE image; empty when it is not one."""
    if data[:2] != b"MZ" or len(data) < 0x40:
        return {}
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        return {}
    count, optional = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
    sections = {}
    for n in range(count):
        name, size, _, raw_size, raw = struct.unpack_from("<8sIIII", data, pe + 24 + optional + 40 * n)
        sections[name.rstrip(b"\0").decode()] = data[raw:raw + min(size, raw_size)]
    return sections


def resolve(name, paths, links):
    """Whether a path exists, through symlinks at any level."""
    for _ in range(40):
        parts = name.split("/")
        for n in range(1, len(parts) + 1):
            head = "/".join(parts[:n])
            if head in links:
                target = posixpath.join("/" + posixpath.dirname(head), links[head], *parts[n:])
                name = posixpath.normpath(target).lstrip("/")
                break
        else:
            return name in paths
    return False


def module_name(path):
    return posixpath.basename(path).split(".ko")[0].replace("-", "_")


def initramfs_list():
    """(modules, firmware, the modules that the image build cannot do without)"""
    lines = [line.split() for line in INITRAMFS_LIST.read_text().splitlines() if line and line[0] != "#"]
    required = re.search(r'^required="([^"]+)"$', BUILDER.read_text(), re.M)[1].split()
    return (
        [name for kind, name in lines if kind == "module"],
        [name for kind, name in lines if kind == "firmware"],
        required,
    )


def check_kernel(kept, modules, release):
    """The kernel must be the stub that carries this kernel's own X13s device tree."""
    name = f"{modules}/vmlinuz"
    sections = pe_sections(kept[name].read_bytes()) if name in kept else {}
    if not sections.get(".linux"):
        return [f"{name} is not a systemd-stub kernel image"]
    errors = []
    dtb = kept.get(f"{modules}/{DTB}")
    if dtb is None:
        errors.append(f"missing {modules}/{DTB}")
    elif sections.get(".dtbauto") != dtb.read_bytes():
        errors.append(f"{name} does not carry {DTB} of the same kernel")
    if BOARD not in sections.get(".hwids", b""):
        errors.append(f"{name} has no hardware ID for the X13s, so the stub would not pick its device tree")
    if sections.get(".uname", b"").rstrip(b"\0").decode() != release:
        errors.append(f"{name} names another kernel release than {release}")
    return errors


def check_initramfs(kept, modules, listing):
    """Each listed driver, everything it depends on, and the firmware."""
    errors, notes = [], []
    dep = kept.get(f"{modules}/modules.dep")
    if dep is None:
        return [f"missing {modules}/modules.dep"], notes
    needs = {}
    for line in dep.read_text().splitlines():
        path, _, others = line.partition(":")
        needs[module_name(path)] = [path, *others.split()]
    builtin = kept.get(f"{modules}/modules.builtin")
    builtin = {module_name(line) for line in builtin.read_text().split()} if builtin else set()

    present = {path.split("/modules/", 1)[-1] for path in listing if "/modules/" in path}
    release = posixpath.basename(modules)
    drivers, firmware, required = initramfs_list()
    for driver in drivers:
        if driver in builtin:
            continue
        if driver not in needs:
            (errors if driver in required else notes).append(f"the kernel has no driver {driver}")
            continue
        for path in needs[driver]:
            if f"{release}/{path}" not in present:
                errors.append(f"{path} ({driver}) is not in the initramfs")
    for name in firmware:
        if not any(path.endswith(f"lib/firmware/{name}{suffix}") for path in listing for suffix in SUFFIXES):
            errors.append(f"firmware {name} is not in the initramfs")
    return errors, notes


def check(paths, links, kept, lister=aurora.initramfs_paths):
    """(what is missing or wrong, what is only worth knowing)"""
    kernels = sorted(
        p.split("/")[3] for p in paths if re.fullmatch(r"usr/lib/modules/[^/]+/vmlinuz", p)
    )
    if len(kernels) != 1:
        return [f"expected one kernel in usr/lib/modules, found {kernels}"], []
    modules = f"usr/lib/modules/{kernels[0]}"
    errors = check_kernel(kept, modules, kernels[0])
    notes = []

    config = kept.get(f"{modules}/config")
    lines = set(config.read_text().splitlines()) if config else set()
    for option in OPTIONS:
        if not lines & {f"CONFIG_{option}=y", f"CONFIG_{option}=m"}:
            errors.append(f"{modules}/config does not set CONFIG_{option}")

    for name in FIRMWARE:
        if not any(resolve(f"usr/lib/firmware/{name}{suffix}", paths, links) for suffix in SUFFIXES):
            errors.append(f"missing firmware {name}")

    if KARGS_FILE not in kept:
        errors.append(f"missing {KARGS_FILE}")
    elif tomllib.loads(kept[KARGS_FILE].read_text()).get("kargs") != KARGS:
        errors.append(f"{KARGS_FILE} does not set exactly: {' '.join(KARGS)}")
    for name, source in COPIES.items():
        if name not in kept or kept[name].read_bytes() != source.read_bytes():
            errors.append(f"{name} is not {source.relative_to(ROOT)}")
    # systemd ignores anything but a link here.
    if BT_WANTS not in links or not resolve(BT_WANTS, paths, links):
        errors.append(f"{BT_WANTS} is not a link to {BT_UNIT}")

    initramfs = kept.get(f"{modules}/initramfs.img")
    if initramfs is None:
        errors.append(f"missing {modules}/initramfs.img")
    else:
        more, notes = check_initramfs(kept, modules, lister(initramfs))
        errors += more
    return errors, notes


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    layout = Path(argv[1])
    with tempfile.TemporaryDirectory(dir=layout.parent) as scratch:
        image = aurora.read_image(aurora.image_layers(layout), Path(scratch), wanted)
        errors, notes = check(*image)
    for note in notes:
        print(f"::warning::{note}")
    for error in errors:
        print(f"::error::{error}")
    print(f"{len(image[0])} paths, {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
