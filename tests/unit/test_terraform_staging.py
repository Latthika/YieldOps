"""Guard the staging template's security boundaries without contacting AWS."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "deploy" / "terraform"


def test_host_has_no_inbound_rules_and_requires_imdsv2():
    service = (ROOT / "modules/service/main.tf").read_text()
    network = (ROOT / "modules/network/main.tf").read_text()
    group = network.split('resource "aws_security_group" "host"', 1)[1]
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


def test_fixed_runtime_and_compute_boundaries():
    service = (ROOT / "modules/service/main.tf").read_text()
    variables = (ROOT / "staging/variables.tf").read_text()
    assert 'resource "aws_iam_role"' not in service
    assert 'data "aws_iam_instance_profile"' in service
    assert 'var.instance_type == "t3.small"' in variables
    assert 'cpu_credits = "standard"' in service
    assert 'owners = ["amazon"]' in variables
    assert "volume_size           = 16" in service
    assert "size              = 8" in service


def test_host_requires_immutable_image_and_deployment_ownership():
    service = (ROOT / "modules/service/main.tf").read_text()
    versions = (ROOT / "staging/versions.tf").read_text()
    variables = (ROOT / "staging/variables.tf").read_text()
    assert "Publish and verify an immutable image digest" in service
    assert "DeploymentId = var.deployment_id" in versions
    assert "var.deployment_id" in variables


def test_host_shutdown_is_only_secondary_safeguard():
    bootstrap = (ROOT / "modules/service/bootstrap.sh.tftpl").read_text()
    assert "--on-active=90m" in bootstrap
    assert "teardown must remove all resources" in bootstrap
