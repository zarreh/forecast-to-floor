"""Fetch the raw competition files into ``data/raw`` and verify them against the manifest.

Two sources, tried in order:

1. The Kaggle API (needs ``~/.kaggle/kaggle.json`` or ``KAGGLE_USERNAME``/``KAGGLE_KEY``).
2. A local folder that already holds the original CSVs (``--from-dir``).
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path

import yaml

from forecast_to_floor.settings import PROJECT_ROOT

MANIFEST_PATH = PROJECT_ROOT / "configs" / "data_manifest.yaml"


class DataFetchError(RuntimeError):
    """Raised when the raw files cannot be fetched or fail verification."""


@dataclass(frozen=True)
class Manifest:
    competition: str
    files: dict[str, str]  # file name -> sha256

    @classmethod
    def load(cls, path: Path = MANIFEST_PATH) -> Manifest:
        raw = yaml.safe_load(path.read_text())
        return cls(competition=raw["competition"], files=dict(raw["files"]))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(raw_dir: Path, manifest: Manifest) -> list[str]:
    """Return a list of problems; an empty list means every file is present and intact."""
    problems = []
    for name, expected in manifest.files.items():
        path = raw_dir / name
        if not path.exists():
            problems.append(f"missing: {name}")
        elif sha256(path) != expected:
            problems.append(f"checksum mismatch: {name}")
    return problems


def kaggle_credentials_available() -> bool:
    if os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY"):
        return True
    if os.environ.get("KAGGLE_API_TOKEN"):
        return True
    config_dir = Path(os.environ.get("KAGGLE_CONFIG_DIR", Path.home() / ".kaggle"))
    return (config_dir / "kaggle.json").exists()


def fetch_from_kaggle(raw_dir: Path, manifest: Manifest) -> None:
    kaggle_bin = shutil.which("kaggle")
    if kaggle_bin is None:
        raise DataFetchError("kaggle CLI not found; run `uv sync`.")
    result = subprocess.run(
        [kaggle_bin, "competitions", "download", "-c", manifest.competition, "-p", str(raw_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise DataFetchError(
            "Kaggle download failed. Accept the competition rules on kaggle.com first.\n"
            + (result.stderr or result.stdout).strip()
        )
    archive = raw_dir / f"{manifest.competition}.zip"
    with zipfile.ZipFile(archive) as zf:
        for name in manifest.files:
            zf.extract(name, raw_dir)
    archive.unlink()


def copy_from_dir(source: Path, raw_dir: Path, manifest: Manifest) -> None:
    for name in manifest.files:
        src = source / name
        if not src.exists():
            raise DataFetchError(f"{src} not found")
        shutil.copy2(src, raw_dir / name)


def fetch(raw_dir: Path, from_dir: Path | None = None, force: bool = False) -> str:
    """Make sure ``raw_dir`` holds verified competition files. Returns the source used."""
    manifest = Manifest.load()
    raw_dir.mkdir(parents=True, exist_ok=True)
    if not force and not verify(raw_dir, manifest):
        return "cache"

    if from_dir is not None:
        copy_from_dir(from_dir, raw_dir, manifest)
        source = f"local:{from_dir}"
    elif kaggle_credentials_available():
        fetch_from_kaggle(raw_dir, manifest)
        source = "kaggle"
    else:
        raise DataFetchError(
            "No Kaggle credentials found. Put kaggle.json in ~/.kaggle/ "
            "or pass --from-dir with a folder holding the original CSVs."
        )

    problems = verify(raw_dir, manifest)
    if problems:
        raise DataFetchError("Verification failed: " + "; ".join(problems))
    return source
