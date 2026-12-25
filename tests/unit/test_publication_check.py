from pathlib import Path

from scripts.check_publication import problems


def test_private_artifacts_are_rejected_without_exposing_contents():
    assert problems(Path(".cache/report.json"), b"{}") == ["private artifact"]
    assert problems(Path(".env"), b"") == ["private artifact"]
    assert problems(Path(".env.example"), b"") == []


def test_detects_credential_shapes():
    token = b"sk-ant-" + b"x" * 30
    assert problems(Path("example.txt"), token) == ["possible credential"]
    assert problems(Path("src/example.py"), b"pass") == []


def test_terraform_private_outputs_are_rejected():
    for name in ("terraform.tfstate.backup", "stage.tfplan", "stage.tfvars"):
        assert problems(Path(name), b"") == ["private artifact"]
    assert problems(Path(".terraform.lock.hcl"), b"") == []
