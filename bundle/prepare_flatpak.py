"""Use the Flathub runtime and native modules with this checkout's Python wheel."""

import json
import shutil
from pathlib import Path
from urllib.error import URLError

import yaml
from platforms.ocr_assets import MODELS, download_verified
from retry import retry

MANIFEST_URL = (
    "https://raw.githubusercontent.com/flathub/com.github.dynobo.normcap/"
    "177c6d912fdd3364e106e07d81af4a3443477d3e/com.github.dynobo.normcap.yml"
)
MANIFEST_SHA256 = "e3acbc12e95e28ee8906f22671ff00100b490335d3154806604e2de233511a9f"


@retry((URLError, TimeoutError), tries=5, delay=2, backoff=2)
def prepare(target: Path) -> str:
    target.mkdir(parents=True, exist_ok=True)
    source = target / "upstream.yml"
    download_verified(source, MANIFEST_URL, MANIFEST_SHA256)
    manifest = yaml.safe_load(source.read_text(encoding="utf-8"))
    modules = manifest["modules"]
    native = {m["name"]: m for m in modules if isinstance(m, dict)}
    # Keep the manifest's checksum and a second distribution host for outages.
    kerberos = native["kerberos"]["sources"][0]
    kerberos["mirror-urls"] = [kerberos["url"]]
    kerberos["url"] = kerberos["url"].replace(
        "https://kerberos.org/dist/", "https://web.mit.edu/kerberos/dist/"
    )
    native["tessdata-fast"]["sources"] = [
        {"type": "file", "url": url, "sha256": digest}
        for url, digest in MODELS.values()
    ]

    # The upstream updater only resolves NormCap's original dependencies. Use the
    # complete locked wheel set, including the Office and PDF dependencies, offline.
    modules[modules.index("python3-dependencies.json")] = {
        "name": "normcap",
        "buildsystem": "simple",
        "build-commands": [
            (
                "python3 -m pip install --no-index --find-links=. "
                "--prefix=${FLATPAK_DEST} 'normcap[pdf]'"
            )
        ],
        "sources": [{"type": "dir", "path": "wheels"}],
    }
    shutil.copytree(
        Path(__file__).parent / "flatpak", target / "metadata", dirs_exist_ok=True
    )
    native["metadata"]["sources"] = [
        {"type": "dir", "path": "metadata", "dest": "bundle/flatpak"}
    ]
    (target / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest["runtime-version"]


if __name__ == "__main__":
    print(prepare(Path("build/flatpak")))  # noqa: T201
