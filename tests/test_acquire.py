from pathlib import Path

import pytest

from forecast_to_floor.data import acquire
from forecast_to_floor.data.acquire import DataFetchError, Manifest


@pytest.fixture
def fake_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Manifest:
    source = tmp_path / "source"
    source.mkdir()
    (source / "a.csv").write_text("x\n1\n")
    manifest = Manifest(competition="demo", files={"a.csv": acquire.sha256(source / "a.csv")})
    monkeypatch.setattr(Manifest, "load", classmethod(lambda cls, path=None: manifest))
    return manifest


def test_fetch_copies_and_verifies(tmp_path: Path, fake_manifest: Manifest) -> None:
    raw = tmp_path / "raw"
    assert acquire.fetch(raw, from_dir=tmp_path / "source").startswith("local:")
    assert acquire.verify(raw, fake_manifest) == []
    assert acquire.fetch(raw) == "cache"


def test_fetch_rejects_modified_file(tmp_path: Path, fake_manifest: Manifest) -> None:
    (tmp_path / "source" / "a.csv").write_text("tampered\n")
    with pytest.raises(DataFetchError, match="checksum mismatch"):
        acquire.fetch(tmp_path / "raw", from_dir=tmp_path / "source")


def test_fetch_without_credentials_or_source_fails(
    tmp_path: Path, fake_manifest: Manifest, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(acquire, "kaggle_credentials_available", lambda: False)
    with pytest.raises(DataFetchError, match="No Kaggle credentials"):
        acquire.fetch(tmp_path / "raw")
