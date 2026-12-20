import hashlib
import json

from scripts.verify_release_candidate import verify


def test_release_verifier_detects_drift_and_unsafe_files(tmp_path):
    root = tmp_path / "candidate"
    root.mkdir()
    readme = root / "README.md"
    readme.write_text("[guide](guide.md)")
    (root / "guide.md").write_text("Guide")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "sha256_by_path": {
                    p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in root.iterdir()
                }
            }
        )
    )
    assert verify(root, manifest) == []
    readme.write_text("[missing](missing.md)")
    (root / ".env").write_text("placeholder")
    findings = verify(root, manifest)
    assert any("manifest mismatch: README.md" in f for f in findings)
    assert any("excluded file: .env" in f for f in findings)
    assert any("broken or external local link" in f for f in findings)
