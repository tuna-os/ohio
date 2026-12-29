"""Print the fisherman recipe the live ISO's installer GUI would build.

Runs inside the installer Flatpak of the booted live ISO, with its shipped
recipe loader and processor, so the install tests cover what the wizard
really sends to fisherman (tuna-os/ohio#471):

    flatpak run --command=python3 "$APP" - DISK [--no-user] < gui-recipe.py

Only the answers a person would type are made up here. It exits non-zero,
before any disk is touched, when the recipe does not carry the ISO's image
and the storage settings of its catalog entry.
"""

import json
import re
import sys
from pathlib import Path


def recipe_problems(recipe, steps, entry, media):
    expected = {
        "image": media["image"],
        "targetImgref": media["targetImgref"],
        "composeFsBackend": entry["composefs"],
        "filesystem": entry["filesystem"],
        "bootloader": entry["bootloader"],
        "flatpakVarPath": entry["flatpak_var_path"],
    }
    problems = [
        f"{key} is {recipe.get(key)!r}, not {value!r}"
        for key, value in expected.items()
        if recipe.get(key) != value
    ]
    if "image" in steps:
        problems.append("the installer did not detect live media")
    return problems


def main(disk, *flags):
    # Import the packages from where the installer's own launcher does.
    launcher = Path("/app/bin/bootc-installer").read_text()
    sys.path.insert(0, re.search(r"^pkgdatadir = '(.+)'$", launcher, re.M).group(1))
    from bootc_installer.defaults.disk_plan import PAGE_FILESYSTEMS, build_disk_finals
    from bootc_installer.utils.processor import Processor
    from bootc_installer.utils.recipe import RecipeLoader
    from bootc_shared.account import DEFAULT_GROUPS

    # A person who leaves the account page empty gets no user.
    username, fullname, password, groups = (
        ("", "", "", []) if "--no-user" in flags
        else ("ohiotest", "Ohio Test", "ohiotest", list(DEFAULT_GROUPS)))
    system = RecipeLoader().raw
    finals = [
        {"language": "en_US.UTF-8"},
        {"keyboard": {"layout": "us"}},
        {"timezone": "Etc/UTC"},
        build_disk_finals({"auto": {"disk": disk}}, PAGE_FILESYSTEMS[0], "ohio-plain-test"),
        {"encryption": {"use_encryption": False, "encryption_key": ""}},
        {"user": {"username": username, "fullname": fullname,
                  "password": password, "groups": groups}},
    ]
    recipe = Processor.gen_install_recipe("", finals, system)

    with open("/run/host/etc/bootc-installer/images.json") as stream:
        entry = json.load(stream)["images"][0]
    with open("/run/host/etc/bootc-installer/media-input.json") as stream:
        media = json.load(stream)
    problems = recipe_problems(recipe, system["steps"], entry, media)
    if problems:
        sys.exit("The installer GUI would install the wrong way: " + "; ".join(problems))
    json.dump(recipe, sys.stdout)


if __name__ == "__main__":
    main(*sys.argv[1:])
