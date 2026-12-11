#!/usr/bin/env python3
"""Sync the Rubix CLI version in the docs with the latest version on npm.

Reads the `latest` version of @rubixkube/rubix from the npm registry and writes it
into cli/installation.mdx. Run by .github/workflows/sync-rubix-cli-version.yml,
or by hand:

    python scripts/update_rubix_cli_version.py           # rewrite the page
    python scripts/update_rubix_cli_version.py --check    # exit 1 if out of date, change nothing

The version is written as literal text rather than an MDX expression on purpose:
Mintlify evaluates {expressions} in the browser, so their values are missing from
the initial HTML that crawlers and LLMs read.
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

PACKAGE = "@rubixkube/rubix"
API_URL = f"https://registry.npmjs.org/{PACKAGE}/latest"

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "cli" / "installation.mdx"

# Anchored on the <span id="rubix-cli-version"> in installation.mdx, which is also
# what rubix-cli-version.js rewrites in the browser.
VERSION_RE = re.compile(r'(<span id="rubix-cli-version">)([^<]+)(</span>)')
PLAIN_VERSION = re.compile(r"^\d+\.\d+\.\d+$")


def latest_version() -> str:
    """Return the version npm's `latest` tag points at."""
    request = urllib.request.Request(
        API_URL,
        headers={"Accept": "application/json", "User-Agent": "rubixkube-docs-version-sync"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            manifest = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"npm returned {error.code} for {API_URL}")
    except urllib.error.URLError as error:
        sys.exit(f"could not reach npm: {error.reason}")

    version = manifest.get("version")
    # Only a plain release: a prerelease never goes on the install page.
    if not isinstance(version, str) or not PLAIN_VERSION.match(version):
        sys.exit(f"npm's latest is not a plain version: {version!r}")
    return version


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit 1 if the docs are out of date, without writing",
    )
    args = parser.parse_args()

    version = latest_version()
    text = TARGET.read_text()

    match = VERSION_RE.search(text)
    if not match:
        sys.exit(
            f'could not find <span id="rubix-cli-version"> in {TARGET.relative_to(ROOT)}. '
            "If the span was removed or renamed, update VERSION_RE to match."
        )

    current = match.group(2)
    if current == version:
        print(f"Already current: {version}")
        return

    if args.check:
        sys.exit(f"Out of date: docs say {current}, npm has {version}")

    TARGET.write_text(VERSION_RE.sub(rf"\g<1>{version}\g<3>", text))
    print(f"Updated {TARGET.relative_to(ROOT)}: {current} -> {version}")


if __name__ == "__main__":
    main()
