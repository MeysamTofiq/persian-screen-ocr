"""Pinned OCR inputs for the Windows, Briefcase and Flatpak builds."""

import hashlib
import urllib.request
from pathlib import Path

_ROOT = "https://raw.githubusercontent.com/tesseract-ocr"
MODELS = {
    "eng": (
        f"{_ROOT}/tessdata_fast/4.1.0/eng.traineddata",
        "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
    ),
    "fas": (
        f"{_ROOT}/tessdata_best/4.1.0/fas.traineddata",
        "99e420969b5ddd2cb135b416316a7ed417c59c4faf9e0d28941348f6448114df",
    ),
}
WINDOWS_INSTALLER = (
    (
        "https://github.com/UB-Mannheim/tesseract/releases/download/"
        "v5.4.0.20240606/tesseract-ocr-w64-setup-5.4.0.20240606.exe"
    ),
    "c885fff6998e0608ba4bb8ab51436e1c6775c2bafc2559a19b423e18678b60c9",
)


def download_verified(target: Path, url: str, sha256: str) -> Path:
    """Only reuse a cached download if the digest still matches."""
    if target.is_file():
        with target.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() == sha256:
                return target
    target.parent.mkdir(exist_ok=True, parents=True)
    partial = target.with_suffix(target.suffix + ".part")
    try:
        urllib.request.urlretrieve(url, partial)  # noqa: S310
        with partial.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != sha256:
                raise ValueError(f"SHA-256 mismatch for {target.name}")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def download_models(target: Path) -> None:
    for language, source in MODELS.items():
        download_verified(target / f"{language}.traineddata", *source)
