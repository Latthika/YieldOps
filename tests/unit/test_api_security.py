import pytest

from yieldops.api.security import load_api_access, load_api_key


def test_production_requires_strong_api_key():
    with pytest.raises(RuntimeError, match="required"):
        load_api_key({"YIELDOPS_ENV": "production"})
    with pytest.raises(RuntimeError, match="at least 32 bytes"):
        load_api_key({"YIELDOPS_ENV": "production", "YIELDOPS_API_KEY": "weak"})
    assert (
        load_api_key({"YIELDOPS_ENV": "production", "YIELDOPS_API_KEY": "a" * 40})
        == "a" * 40
    )


def test_development_keeps_authentication_optional():
    assert load_api_key({"YIELDOPS_ENV": "development"}) is None


def test_surrounding_whitespace_is_rejected():
    with pytest.raises(RuntimeError, match="surrounding whitespace"):
        load_api_key({"YIELDOPS_API_KEY": " " + "a" * 32})


def test_production_accepts_named_role_scoped_principals():
    import json

    policy = load_api_access(
        {
            "YIELDOPS_ENV": "production",
            "YIELDOPS_API_KEYS_JSON": json.dumps(
                [
                    {
                        "subject": "reader",
                        "token": "r" * 40,
                        "roles": ["telemetry"],
                    }
                ]
            ),
        }
    )
    assert not policy.allow_anonymous
    assert [(item.subject, item.roles) for item in policy.principals] == [
        ("reader", frozenset({"telemetry"}))
    ]
    assert policy.principals[0].token_sha256 != ("r" * 40).encode()


def test_role_scoped_key_configuration_rejects_bad_and_duplicate_entries():
    import json

    with pytest.raises(RuntimeError, match="at least 32 bytes"):
        load_api_access(
            {
                "YIELDOPS_API_KEYS_JSON": json.dumps(
                    [{"subject": "reader", "token": "short", "roles": ["telemetry"]}]
                )
            }
        )
    with pytest.raises(RuntimeError, match="selected from"):
        load_api_access(
            {
                "YIELDOPS_API_KEYS_JSON": json.dumps(
                    [{"subject": "reader", "token": "r" * 40, "roles": ["root"]}]
                )
            }
        )
    with pytest.raises(RuntimeError, match="unique"):
        load_api_access(
            {
                "YIELDOPS_API_KEYS_JSON": json.dumps(
                    [
                        {
                            "subject": "reader",
                            "token": "r" * 40,
                            "roles": ["telemetry"],
                        },
                        {"subject": "reader", "token": "t" * 40, "roles": ["metrics"]},
                    ]
                )
            }
        )


def test_metrics_key_is_a_metrics_only_principal():
    policy = load_api_access({"YIELDOPS_METRICS_API_KEY": "m" * 40})
    principal = policy.principals[0]
    assert principal.subject == "prometheus"
    assert principal.roles == frozenset({"metrics"})


def test_file_backed_principals_and_metrics(tmp_path):
    import json

    keys = tmp_path / "principals"
    keys.write_text(
        json.dumps([{"subject": "reader", "token": "r" * 40, "roles": ["telemetry"]}])
        + "\n"
    )
    metrics = tmp_path / "metrics"
    metrics.write_text("m" * 40 + "\n")
    policy = load_api_access(
        {
            "YIELDOPS_ENV": "production",
            "YIELDOPS_API_KEYS_JSON_FILE": str(keys),
            "YIELDOPS_METRICS_API_KEY_FILE": str(metrics),
        }
    )
    assert not policy.allow_anonymous
    assert {p.subject: p.roles for p in policy.principals} == {
        "reader": frozenset({"telemetry"}),
        "prometheus": frozenset({"metrics"}),
    }


def test_secret_file_errors_do_not_disclose_values(tmp_path):
    key = tmp_path / "key"
    key.write_text("s" * 40)
    with pytest.raises(RuntimeError, match="configure only"):
        load_api_access(
            {"YIELDOPS_API_KEY": "t" * 40, "YIELDOPS_API_KEY_FILE": str(key)}
        )
    with pytest.raises(RuntimeError, match="unable to read") as error:
        load_api_access({"YIELDOPS_API_KEY_FILE": str(tmp_path / "missing")})
    assert str(tmp_path) not in str(error.value)
    key.write_bytes(b"x" * 65537)
    with pytest.raises(RuntimeError, match="unable to read"):
        load_api_access({"YIELDOPS_API_KEY_FILE": str(key)})


def test_file_loaded_key_enforces_api_roles(tmp_path, monkeypatch):
    import json

    from fastapi.testclient import TestClient

    from yieldops.api import main

    key = tmp_path / "principals"
    key.write_text(
        json.dumps([{"subject": "reader", "token": "r" * 40, "roles": ["telemetry"]}])
    )
    monkeypatch.setattr(
        main, "api_access", load_api_access({"YIELDOPS_API_KEYS_JSON_FILE": str(key)})
    )
    headers = {"Authorization": "Bearer " + "r" * 40}
    with TestClient(main.app) as client:
        assert client.get("/v1/telemetry/summary", headers=headers).status_code == 200
        assert (
            client.post(
                "/v1/inference", headers=headers, json={"prompt": "test"}
            ).status_code
            == 403
        )
        assert client.get("/v1/telemetry/summary").status_code == 401
