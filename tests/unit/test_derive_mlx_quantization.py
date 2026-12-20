from pathlib import Path

import pytest

from scripts.derive_mlx_quantization import derive, sha256_file


def test_hash_and_refuse_existing_destination(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "config.json").write_text("{}")
    destination = tmp_path / "existing"
    destination.mkdir()
    assert len(sha256_file(source / "config.json")) == 64
    with pytest.raises(FileExistsError):
        derive(source, destination)


def test_invalid_source_rejected_before_loading_mlx(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    with pytest.raises(ValueError, match="local model"):
        derive(source, tmp_path / "new")
