from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_kubernetes_example_has_private_service_and_secret_references():
    # JSON-compatible structure is verified with the Ruby YAML parser when available
    # in the separate manifest validation step.
    manifest = (ROOT / "deploy/kubernetes/deployment.yaml").read_text()
    assert "type: ClusterIP" in manifest
    assert "secretKeyRef:" in manifest
    assert "YIELDOPS_API_KEYS_JSON_FILE" in manifest
    assert "secretName: yieldops-runtime" in manifest
    assert "readOnly: true" in manifest
    assert "readOnlyRootFilesystem: true" in manifest
    assert "path: /ready" in manifest
    assert "path: /health" in manifest


def test_kustomization_references_existing_manifest():
    manifest = (ROOT / "deploy/kubernetes/kustomization.yaml").read_text()
    assert "deployment.yaml" in manifest
    assert (ROOT / "deploy/kubernetes/deployment.yaml").is_file()
