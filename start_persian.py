"""Launch the Persian edition without changing machine-wide OCR settings."""

import argparse
import os
import shutil
import sys
from pathlib import Path


def find_tesseract(explicit: Path | None) -> Path:
    candidates = [explicit] if explicit else []
    if found := shutil.which("tesseract"):
        candidates.append(Path(found).parent)
    for variable in ("ProgramFiles", "LOCALAPPDATA"):
        if value := os.environ.get(variable):
            base = Path(value)
            candidates.extend(
                [base / "Tesseract-OCR", base / "Programs" / "Tesseract-OCR"]
            )
    candidates.append(Path(__file__).parent / "tesseract")
    # Reuse an existing local OCR installation; never copy its application code.
    candidates.extend(Path(__file__).parent.parent.glob("Persian-OCR-App*/Tesseract"))
    for candidate in candidates:
        if candidate and (candidate / "tesseract.exe").is_file():
            models = candidate / "tessdata"
            if all(
                (models / f"{language}.traineddata").is_file()
                for language in ("fas", "eng")
            ):
                return candidate.resolve()
    raise RuntimeError(
        "Install Tesseract with Persian (fas) and English (eng) models, or use "
        "--tesseract-dir PATH."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tesseract-dir", type=Path)
    args, remaining = parser.parse_known_args()
    directory = find_tesseract(args.tesseract_dir)
    os.environ["PATH"] = str(directory) + os.pathsep + os.environ.get("PATH", "")
    os.environ["TESSDATA_PREFIX"] = str(directory / "tessdata")
    os.environ["LANGUAGE"] = "fa"
    from normcap.app import run

    sys.argv = [
        sys.argv[0],
        "--language",
        "fas",
        "eng",
        "--tray",
        "true",
        "--show-introduction",
        "false",
        *remaining,
    ]
    run()


if __name__ == "__main__":
    main()
