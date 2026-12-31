"""scripts/check-x13s-image.py against a small made-up OCI layout."""

import hashlib
import importlib.util
import io
import json
import pathlib
import re
import struct
import tarfile
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("check_x13s", ROOT / "scripts/check-x13s-image.py")
check_x13s = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_x13s)

SPEC = importlib.util.spec_from_file_location("bt_address", ROOT / "files/x13s/bt-address.py")
bt_address = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bt_address)

RELEASE = "7.3.11"
K = f"usr/lib/modules/{RELEASE}"
FW = "usr/lib/firmware"
DRIVERS, FIRMWARE, REQUIRED = check_x13s.initramfs_list()
# One driver of the list is built in, and one is not in this kernel at all.
BUILTIN, ABSENT = "nvme", "i2c_hid_of_elan"
LOADABLE = [d for d in DRIVERS if d not in (BUILTIN, ABSENT)]


def pe(sections):
    """A PE image with only what pe_sections() reads."""
    header = 0x40 + 24 + 40 * len(sections)
    table, body = b"", b""
    for name, data in sections.items():
        table += struct.pack("<8sIIII16x", name.encode(), len(data), 0, len(data) + 8, header + len(body))
        body += data + bytes(8)  # raw data is padded; the virtual size is exact
    coff = struct.pack("<HHIIIHH", 0xAA64, len(sections), 0, 0, 0, 0, 0)
    return b"MZ".ljust(0x3C, b"\0") + struct.pack("<I", 0x40) + b"PE\0\0" + coff + table + body


STUB = {".linux": b"kernel", ".dtbauto": b"tree", ".hwids": b"..lenovo,thinkpad-x13s\0", ".uname": RELEASE.encode()}
FILES = {
    f"{K}/vmlinuz": pe(STUB),
    f"{K}/{check_x13s.DTB}": b"tree",
    f"{K}/config": "".join(f"CONFIG_{o}=m\n" for o in check_x13s.OPTIONS).encode(),
    # msm also needs a helper that initramfs.list does not name.
    f"{K}/modules.dep": "".join(
        f"kernel/{d.replace('_', '-')}.ko.zst:{' kernel/helper.ko.zst' if d == 'msm' else ''}\n" for d in LOADABLE
    ).encode() + b"kernel/helper.ko.zst:\n",
    f"{K}/modules.builtin": f"kernel/{BUILTIN}.ko\n".encode(),
    f"{K}/initramfs.img": b"new",
    check_x13s.KARGS_FILE: f"kargs = {json.dumps(check_x13s.KARGS)}\n".encode(),
    **{name: source.read_bytes() for name, source in check_x13s.COPIES.items()},
    **{f"{FW}/{name}.zst": b"" for name in check_x13s.FIRMWARE},
}
LINKS = {check_x13s.BT_WANTS: "../x13s-bt-address.service"}
INITRAMFS = [
    *(f"usr/lib/modules/{RELEASE}/kernel/{d.replace('_', '-')}.ko.zst" for d in LOADABLE),
    f"usr/lib/modules/{RELEASE}/kernel/helper.ko.zst",
    *(f"usr/lib/firmware/{name}.zst" for name in FIRMWARE),
]


def layer(files, links):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as tar:
        for name, body in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
        for name, target in links.items():
            info = tarfile.TarInfo(name)
            info.type, info.linkname = tarfile.SYMTYPE, target
            tar.addfile(info)
    return data.getvalue()


def write_layout(root, layers):
    (root / "blobs/sha256").mkdir(parents=True)

    def put(body):
        digest = hashlib.sha256(body).hexdigest()
        (root / "blobs/sha256" / digest).write_bytes(body)
        return {"digest": "sha256:" + digest}

    manifest = put(json.dumps({"layers": [put(body) for body in layers]}).encode())
    (root / "index.json").write_text(json.dumps({"manifests": [manifest]}))


class BluetoothAddress(unittest.TestCase):
    def test_each_laptop_keeps_its_own(self):
        one, two = bt_address.derive("0" * 31 + "1\n"), bt_address.derive("0" * 31 + "2\n")
        self.assertEqual(one, bt_address.derive("0" * 31 + "1"))
        self.assertNotEqual(one, two)
        for addr in (one, two):
            self.assertEqual(len(addr), 6)
            self.assertEqual(addr[0] & 3, 2)  # locally administered, not multicast

    def test_an_address_someone_wrote(self):
        self.assertEqual(bt_address.parse("02:00:00:aa:BB:01\n"), bytes.fromhex("020000aabb01"))
        for text in ("", "02:00:00:aa:bb", "02-00-00-aa-bb-01", "02:00:00:aa:bb:zz"):
            with self.subTest(text), self.assertRaises(ValueError):
                bt_address.parse(text)


class CheckImage(unittest.TestCase):
    def run_check(self, files=FILES, initramfs=INITRAMFS, links=LINKS, below=None):
        with tempfile.TemporaryDirectory() as temp:
            root, scratch = pathlib.Path(temp) / "image", pathlib.Path(temp) / "scratch"
            scratch.mkdir()
            write_layout(root, ([layer(below, {})] if below else []) + [layer(files, links)])
            image = check_x13s.aurora.read_image(
                check_x13s.aurora.image_layers(root), scratch, check_x13s.wanted)
            self.seen = {name: path.read_bytes() for name, path in image[2].items()}
            return check_x13s.check(*image, lister=lambda _: initramfs)

    def errors(self, **kwargs):
        return self.run_check(**kwargs)[0]

    def test_complete(self):
        errors, notes = self.run_check()
        self.assertEqual(errors, [])
        self.assertEqual(notes, [f"the kernel has no driver {ABSENT}"])

    def test_each_missing_file_is_reported(self):
        for name in FILES:
            with self.subTest(name):
                self.assertTrue(self.errors(files={k: v for k, v in FILES.items() if k != name}))

    def test_each_missing_initramfs_file_is_reported(self):
        for name in INITRAMFS:
            with self.subTest(name):
                self.assertTrue(self.errors(initramfs=[n for n in INITRAMFS if n != name]))

    def test_each_missing_kernel_option_is_reported(self):
        config = FILES[f"{K}/config"].decode()
        for option in check_x13s.OPTIONS:
            with self.subTest(option):
                body = config.replace(f"CONFIG_{option}=m\n", f"# CONFIG_{option} is not set\n").encode()
                self.assertEqual(len(self.errors(files=FILES | {f"{K}/config": body})), 1)

    def test_a_required_driver_the_kernel_lacks_is_an_error(self):
        dep = FILES[f"{K}/modules.dep"].replace(b"kernel/panel-edp.ko.zst:\n", b"")
        self.assertIn("the kernel has no driver panel_edp", self.errors(files=FILES | {f"{K}/modules.dep": dep}))

    def test_wrong_kernel_images_are_reported(self):
        cases = {
            "the kernel as the package ships it": b"MZ" + bytes(200),
            "another kernel's device tree": pe(STUB | {".dtbauto": b"old tree"}),
            "no device tree": pe({k: v for k, v in STUB.items() if k != ".dtbauto"}),
            "no X13s hardware ID": pe(STUB | {".hwids": b"lenovo,other"}),
            "another release": pe(STUB | {".uname": b"7.3.10"}),
        }
        for label, body in cases.items():
            with self.subTest(label):
                self.assertEqual(len(self.errors(files=FILES | {f"{K}/vmlinuz": body})), 1)

    def test_other_kernel_arguments_are_reported(self):
        body = b'kargs = ["arm64.nopauth"]\n'
        self.assertEqual(len(self.errors(files=FILES | {check_x13s.KARGS_FILE: body})), 1)

    def test_bluetooth_service_that_nothing_starts(self):
        copied = FILES | {check_x13s.BT_WANTS: FILES[check_x13s.BT_UNIT]}
        self.assertEqual(len(self.errors(links={})), 1)
        self.assertEqual(len(self.errors(files=copied, links={})), 1)
        self.assertEqual(len(self.errors(links={check_x13s.BT_WANTS: "../other.service"})), 1)

    def test_two_kernels_are_reported(self):
        self.assertEqual(len(self.errors(files=FILES | {"usr/lib/modules/7.3.10/vmlinuz": b""})), 1)

    def test_firmware_behind_a_directory_link(self):
        files = {k.replace("hw2.1", "hw2.0"): v for k, v in FILES.items()}
        links = LINKS | {f"{FW}/ath11k/WCN6855/hw2.1": "hw2.0"}
        self.assertEqual(self.errors(files=files, links=links), [])
        self.assertTrue(self.errors(files=files, links=LINKS | {f"{FW}/ath11k/WCN6855/hw2.1": "hw9"}))

    def test_a_replaced_file_is_read_from_the_last_layer(self):
        # x13s-image.sh replaces the kernel and the initramfs in a later layer.
        # A replaced file must not share its copy with another file.
        below = {f"{K}/config": FILES[f"{K}/config"], f"{K}/vmlinuz": b"stock", f"{K}/initramfs.img": b"stock"}
        self.assertEqual(self.errors(below=below), [])
        for name in below:
            self.assertEqual(self.seen[name], FILES[name], name)


class Agreement(unittest.TestCase):
    """The X13s settings that more than one file repeats."""

    def test_kernel_arguments(self):
        built = re.search(r"kargs = (\[.*?\])", (ROOT / "scripts/x13s-image.sh").read_text())[1]
        self.assertEqual(json.loads(built), check_x13s.KARGS)
        live = re.search(r'ARCH_KARGS="( .*)"', (ROOT / "ohio/src/build-iso.sh").read_text())[1].split()
        self.assertLessEqual(set(check_x13s.KARGS), set(live))


if __name__ == "__main__":
    unittest.main()
