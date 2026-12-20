"""Derive a local 2-bit MLX checkpoint from an existing quantized checkpoint."""

import argparse
import hashlib
import os
import tempfile
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def derive(source: Path, destination: Path) -> dict[str, str]:
    """Convert local files only. Refuse to overwrite an existing destination."""
    source = source.resolve(strict=True)
    destination = destination.absolute()
    if not source.is_dir() or not (source / "config.json").is_file():
        raise ValueError("source must be a local model directory with config.json")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("destination already exists")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from mlx_lm.convert import convert

    with tempfile.TemporaryDirectory(prefix="yieldops-dequant-") as temporary:
        intermediate = Path(temporary) / "model"
        convert(hf_path=str(source), mlx_path=str(intermediate), dequantize=True)
        convert(
            hf_path=str(intermediate),
            mlx_path=str(destination),
            quantize=True,
            q_bits=2,
            q_group_size=64,
        )
    return {
        name: sha256_file(destination / name)
        for name in ("config.json", "model.safetensors")
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    hashes = derive(args.source, args.destination)
    for name, digest in hashes.items():
        print(f"{digest}  {name}")


if __name__ == "__main__":
    main()
