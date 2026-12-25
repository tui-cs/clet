#!/usr/bin/env python3
"""Raise the resolved Terminal.Gui version to the minimum Terminal.Gui.Editor requires."""

from __future__ import annotations

import argparse
import importlib
import os
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

# Sibling script; its file name is not a valid identifier, so a plain import statement cannot load it.
pins = importlib.import_module ("check-tg-pins-fresh")

NUSPEC_URL = "https://api.nuget.org/v3-flatcontainer/terminal.gui.editor/{0}/terminal.gui.editor.nuspec"

# "2.4.6" and "[2.4.6, )" both mean ">= 2.4.6". Any other range has no single version to raise to.
MINIMUM_PATTERN = re.compile (r"^(?:\[\s*(?P<range>[^\s,\[\]()]+)\s*,\s*\)|(?P<plain>[^\s,\[\]()]+))$")


def main () -> int:
    parser = argparse.ArgumentParser (description=__doc__)
    parser.add_argument ("--terminal-gui-version", required=True, help="Resolved Terminal.Gui version.")
    parser.add_argument ("--terminal-gui-editor-version", required=True, help="Resolved Terminal.Gui.Editor version.")
    parser.add_argument ("--attempts", type=int, default=20, help="How often to try fetching the nuspec.")
    parser.add_argument ("--delay", type=float, default=15, help="Seconds between attempts.")
    args = parser.parse_args ()

    tg_version = args.terminal_gui_version
    editor_version = args.terminal_gui_editor_version

    try:
        pins.parse_version (editor_version)
        nuspec = fetch_nuspec (editor_version, args.attempts, args.delay)
        required = required_terminal_gui (nuspec)
        too_low = pins.compare_versions (tg_version, required) < 0
    except (RuntimeError, ValueError, ET.ParseError) as ex:
        pins.report_error (
            f"Could not check Terminal.Gui {tg_version} against Terminal.Gui.Editor {editor_version}: {ex}"
        )
        return 1

    print (f"Terminal.Gui.Editor {editor_version} requires Terminal.Gui >= {required}")

    if too_low:
        prefix = "::notice::" if os.environ.get ("GITHUB_ACTIONS") == "true" else ""
        print (f"{prefix}Raising Terminal.Gui from {tg_version} to {required}, the minimum Editor {editor_version} accepts.")
        tg_version = required

    print (f"Terminal.Gui version: {tg_version}")

    append_to_env_file ("GITHUB_OUTPUT", f"tg_version={tg_version}")
    append_to_env_file (
        "GITHUB_STEP_SUMMARY",
        f"- TG version used: `{tg_version}` (Editor `{editor_version}` requires >= `{required}`)",
    )

    return 0


def fetch_nuspec (editor_version: str, attempts: int, delay: float) -> bytes:
    url = NUSPEC_URL.format (editor_version.split ("+")[0].lower ())

    for attempt in range (1, attempts + 1):
        try:
            with urllib.request.urlopen (url, timeout=30) as response:
                return response.read ()
        except (urllib.error.URLError, OSError) as ex:
            # 404 is retried too: a version published moments ago may not be served yet.
            print (f"Attempt {attempt}/{attempts}: {url}: {ex}", flush=True)

        if attempt < attempts:
            time.sleep (delay)

    raise RuntimeError (f"{url} was not available after {attempts} attempts")


def required_terminal_gui (nuspec: bytes) -> str:
    ranges = [
        element.get ("version", "").strip ()
        for element in ET.fromstring (nuspec).iterfind (".//{*}dependency")
        if element.get ("id", "").lower () == "terminal.gui"
    ]
    if not ranges:
        raise RuntimeError ("the nuspec has no Terminal.Gui dependency")

    minimums = []
    for version_range in ranges:
        match = MINIMUM_PATTERN.match (version_range)
        if match is None:
            raise RuntimeError (f"unsupported Terminal.Gui dependency range '{version_range}'")

        minimums.append (match.group ("range") or match.group ("plain"))

    return max (minimums, key=pins.VersionKey)


def append_to_env_file (variable: str, line: str) -> None:
    path = os.environ.get (variable)
    if path:
        with open (path, "a", encoding="utf-8") as file:
            file.write (line + "\n")


if __name__ == "__main__":
    sys.exit (main ())
