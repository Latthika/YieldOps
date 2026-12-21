"""Guard the staging template's security boundaries without contacting AWS."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "deploy" / "terraform"


def test_host_has_no_inbound_rules_and_requires_imdsv2():
    service = (ROOT / "modules/service/main.tf").read_text()
    group = service.split('resource "aws_security_group" "host"', 1)[1].split(
        'resource "aws_iam_role" "host"', 1
    )[0]
    assert "ingress" not in group
    assert 'http_tokens   = "required"' in service
    assert "encrypted         = true" in service


def test_bootstrap_uses_private_binding_and_runtime_secret_reference():
    bootstrap = (ROOT / "modules/service/bootstrap.sh.tftpl").read_text()
    assert "-p 127.0.0.1:8000:8000" in bootstrap
    assert "YIELDOPS_ENV=production" in bootstrap
    assert "ssm get-parameter" in bootstrap
    assert "YIELDOPS_INFERENCE_BACKEND=simulated" in bootstrap
    assert "--with-decryption" in bootstrap
    assert "set -x" not in bootstrap


def test_private_terraform_artifacts_are_ignored():
    ignore = (ROOT.parents[1] / ".gitignore").read_text()
    for pattern in ("**/.terraform/", "*.tfstate", "*.tfplan", "*.tfvars"):
        assert pattern in ignore
