"""Use the Flathub runtime and native modules with this checkout's Python wheel."""

import json
import shutil
from pathlib import Path
from urllib.error import URLError

import yaml
from platforms.utils import TESSDATA_SHA256, TESSDATA_URL, download_verified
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
    download_verified(MANIFEST_URL, source, MANIFEST_SHA256)
    manifest = yaml.safe_load(source.read_text(encoding="utf-8"))
    modules = manifest["modules"]
    native = {m["name"]: m for m in modules if isinstance(m, dict)}
    native["tessdata-fast"]["sources"] = [
        {"type": "file", "url": f"{TESSDATA_URL}/{lang}.traineddata", "sha256": digest}
        for lang, digest in TESSDATA_SHA256.items()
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
