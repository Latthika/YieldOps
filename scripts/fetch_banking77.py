"""Fetch only the pinned public dataset; verify bytes before caching."""

import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "experiments/quality_v03/protocol.json"
CACHE = ROOT / ".cache/banking77"


def main() -> None:
    dataset = json.loads(PROTOCOL.read_text())["dataset"]
    CACHE.mkdir(parents=True, exist_ok=True)
    for split in ("train", "test"):
        url = (
            "https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/"
            f"{dataset['revision']}/banking_data/{split}.csv"
        )
        path = CACHE / f"{split}.csv"
        if path.exists():
            data = path.read_bytes()
        else:
            with urlopen(url, timeout=30) as response:
                data = response.read(10_000_001)
            if len(data) > 10_000_000:
                raise ValueError("dataset exceeds size limit")
        if hashlib.sha256(data).hexdigest() != dataset[f"{split}_sha256"]:
            raise ValueError(f"{split} checksum mismatch")
        if not path.exists():
            path.write_bytes(data)
        print(f"{split}: verified {len(data)} bytes")


if __name__ == "__main__":
    main()
