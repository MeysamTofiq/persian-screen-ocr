"""Build a portable, offline Windows distribution from a clean, locked venv."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from importlib.metadata import distribution, version
from pathlib import Path

from platforms.ocr_assets import WINDOWS_INSTALLER, download_models, download_verified

ROOT = Path(__file__).resolve().parents[1]
APP = "PersianScreenOCR"


def _version_file(work: Path, release: str) -> Path:
    components = (*map(int, release.split(".")), 0)
    path = work / "version.txt"
    path.write_text(
        f"""VSVersionInfo(
      ffi=FixedFileInfo(filevers={components}, prodvers={components}, fileType=1),
      kids=[StringFileInfo([StringTable('040904B0', [
        StringStruct('ProductName', 'Persian Screen OCR'),
        StringStruct('FileDescription', 'Persian Screen OCR (NormCap by dynobo)'),
        StringStruct('ProductVersion', '{release}'),
        StringStruct('FileVersion', '{release}')])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])])""",
        encoding="utf-8",
    )
    return path


def _install_engine(cache: Path, target: Path, work: Path) -> None:
    seven_zip = shutil.which("7z") or str(
        Path(os.environ["PROGRAMFILES"]) / "7-Zip" / "7z.exe"
    )
    setup = download_verified(cache / "tesseract-setup.exe", *WINDOWS_INSTALLER)
    download_models(cache)
    extract = work / "engine"
    subprocess.run(  # noqa: S603
        [seven_zip, "x", "-y", f"-o{extract}", str(setup)], check=True
    )
    target.mkdir()
    for file in [extract / "tesseract.exe", *extract.glob("*.dll")]:
        shutil.copy2(file, target)
    shutil.copytree(extract / "doc", target / "doc")
    for language in ("eng", "fas"):
        (target / "tessdata").mkdir(exist_ok=True)
        shutil.copy2(cache / f"{language}.traineddata", target / "tessdata")


def _notices(target: Path) -> None:
    for name in ("LICENSE", "README.md", "README.fa.md", "RELEASE.md"):
        shutil.copy2(ROOT / name, target)
    licenses = target / "licenses"
    licenses.mkdir()
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.is_file():
        shutil.copy2(python_license, licenses / "Python.txt")
    for name in (
        "numpy",
        "lxml",
        "opencv-python-headless",
        "PySide6-Essentials",
        "shiboken6",
        "python-docx",
        "zxing-cpp",
        "pypdfium2",
        "typing-extensions",
        "jeepney",
        "openpyxl",
        "et-xmlfile",
        "pyinstaller",
    ):
        dist = distribution(name)
        for file in dist.files or []:
            if ".dist-info/" in str(file) and (
                "licenses" in file.parts
                or file.name.upper().startswith(
                    ("LICENSE", "LICENCE", "COPYING", "NOTICE")
                )
            ):
                destination = licenses / name / Path(*file.parts[1:])
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(file.locate(), destination)


def build(cache: Path, output: Path) -> None:
    release = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"][
        "version"
    ]
    if version("normcap") != release:
        raise RuntimeError("Sync the virtual environment before packaging")
    output.mkdir(exist_ok=True, parents=True)
    target = output / APP
    if target.exists():
        raise FileExistsError(f"Choose an empty output directory: {target}")
    work = ROOT / "build" / "windows"
    work.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from bundle.l10n import compile_locales; compile_locales()",
        ],
        cwd=ROOT,
        check=True,
    )
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage = Path(tmp)
        subprocess.run(  # noqa: S603
            [
                sys.executable,
                "-m",
                "PyInstaller",
                "--noconfirm",
                "--windowed",
                "--onedir",
                "--noupx",
                "--name",
                APP,
                "--specpath",
                str(work),
                "--workpath",
                str(work),
                "--distpath",
                str(stage),
                "--version-file",
                str(_version_file(work, release)),
                "--icon",
                str(ROOT / "bundle/imgs/normcap.ico"),
                "--copy-metadata",
                "normcap",
                "--hidden-import",
                "normcap.gui.resources",
                "--hidden-import",
                "pypdfium2",
                "--collect-data",
                "docx",
                "--exclude-module",
                "PIL",
                "--exclude-module",
                "torch",
                "--collect-data",
                "normcap",
                str(ROOT / "start_persian.py"),
            ],
            cwd=ROOT,
            check=True,
        )
        package = stage / APP
        for file in package.glob("_internal/*.dist-info/direct_url.json"):
            file.unlink()
        _install_engine(cache, package / "tesseract", stage)
        _notices(package)
        report = stage / "self-test.json"
        subprocess.run(  # noqa: S603
            [str(package / f"{APP}.exe"), "--self-test", str(report)],
            cwd=stage,
            check=True,
            timeout=90,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
        )
        if json.loads(report.read_text("utf-8"))["version"] != release:
            raise RuntimeError("Packaged version mismatch")
        shutil.move(str(package), target)
    shutil.make_archive(
        str(output / f"{APP}-{release}-windows-x64"), "zip", output, APP
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "build/downloads")
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    build(args.cache.resolve(), args.output.resolve())
