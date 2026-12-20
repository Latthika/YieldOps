"""API-key authentication and route-role authorization helpers."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer_scheme = HTTPBearer(auto_error=False)
API_ROLES = frozenset({"inference", "telemetry", "metrics", "optimizer", "reviewer"})
_SUBJECT_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_FILE_BACKED_KEYS = (
    "YIELDOPS_API_KEY",
    "YIELDOPS_API_KEYS_JSON",
    "YIELDOPS_METRICS_API_KEY",
)


def _resolve_secret_files(environment: Mapping[str, str]) -> dict[str, str]:
    """Read explicitly configured secret mounts without exposing their contents."""
    resolved = dict(environment)
    for key in _FILE_BACKED_KEYS:
        filename = environment.get(key + "_FILE", "")
        if not filename:
            continue
        if environment.get(key, ""):
            raise RuntimeError(f"configure only {key} or {key}_FILE")
        try:
            with Path(filename).open("rb") as source:
                content = source.read(65537)
            if len(content) > 65536:
                raise ValueError
            resolved[key] = content.decode("utf-8").rstrip("\n")
            if not resolved[key]:
                raise ValueError
        except (OSError, UnicodeError, ValueError):
            raise RuntimeError(f"unable to read a valid {key}_FILE") from None
    return resolved


@dataclass(frozen=True)
class APIPrincipal:
    """A named caller identity and its allowed API actions."""

    subject: str
    token_sha256: bytes
    roles: frozenset[str]


@dataclass(frozen=True)
class APIAccessPolicy:
    """Configured principals plus the local-development anonymous policy."""

    principals: tuple[APIPrincipal, ...]
    allow_anonymous: bool


def _validated_principal(subject: str, token: str, roles: object) -> APIPrincipal:
    if not isinstance(subject, str) or not _SUBJECT_PATTERN.fullmatch(subject):
        raise RuntimeError(
            "API principal subject must be a simple 1–64 character identifier"
        )
    if not isinstance(token, str) or token != token.strip() or len(token.encode()) < 32:
        raise RuntimeError(
            "API principal tokens must be at least 32 bytes without surrounding whitespace"
        )
    if (
        not isinstance(roles, list)
        or not roles
        or any(not isinstance(role, str) for role in roles)
    ):
        raise RuntimeError("API principal roles must be a non-empty list of role names")
    role_set = frozenset(roles)
    if not role_set <= API_ROLES:
        raise RuntimeError(
            f"API principal roles must be selected from: {', '.join(sorted(API_ROLES))}"
        )
    return APIPrincipal(
        subject=subject,
        token_sha256=hashlib.sha256(token.encode("utf-8")).digest(),
        roles=role_set,
    )


def load_api_key(environment: Mapping[str, str]) -> str | None:
    """Load the optional legacy admin key; require it in production."""
    key = environment.get("YIELDOPS_API_KEY", "")
    deployment_environment = (
        environment.get("YIELDOPS_ENV", "development").strip().lower()
    )
    if not key:
        if deployment_environment == "production":
            raise RuntimeError(
                "YIELDOPS_API_KEY is required when YIELDOPS_ENV=production"
            )
        return None
    if key != key.strip() or len(key.encode("utf-8")) < 32:
        raise RuntimeError(
            "YIELDOPS_API_KEY must be at least 32 bytes with no surrounding whitespace"
        )
    return key


def load_api_access(environment: Mapping[str, str]) -> APIAccessPolicy:
    """Load a legacy admin key and/or named, role-scoped API principals."""
    environment = _resolve_secret_files(environment)
    normalized_environment = (
        environment.get("YIELDOPS_ENV", "development").strip().lower()
    )
    legacy_environment = dict(environment)
    if not legacy_environment.get("YIELDOPS_API_KEY"):
        # The legacy helper retains its direct production validation contract.
        legacy_environment["YIELDOPS_ENV"] = "development"
    legacy_key = load_api_key(legacy_environment)
    principals: list[APIPrincipal] = []
    if legacy_key is not None:
        principals.append(
            _validated_principal("legacy-admin", legacy_key, sorted(API_ROLES))
        )

    role_keys_json = environment.get("YIELDOPS_API_KEYS_JSON", "").strip()
    if role_keys_json:
        try:
            role_entries = json.loads(role_keys_json)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "YIELDOPS_API_KEYS_JSON must contain a JSON list"
            ) from exc
        if not isinstance(role_entries, list):
            raise RuntimeError("YIELDOPS_API_KEYS_JSON must contain a JSON list")
        for entry in role_entries:
            if not isinstance(entry, dict) or set(entry) != {
                "subject",
                "token",
                "roles",
            }:
                raise RuntimeError(
                    "each API principal must contain subject, token, and roles"
                )
            principals.append(
                _validated_principal(entry["subject"], entry["token"], entry["roles"])
            )

    metrics_key = environment.get("YIELDOPS_METRICS_API_KEY", "")
    if metrics_key:
        principals.append(_validated_principal("prometheus", metrics_key, ["metrics"]))

    subjects = [principal.subject for principal in principals]
    digests = [principal.token_sha256 for principal in principals]
    if len(subjects) != len(set(subjects)):
        raise RuntimeError("API principal subjects must be unique")
    if len(digests) != len(set(digests)):
        raise RuntimeError("API principal tokens must be unique")
    if normalized_environment == "production" and not principals:
        raise RuntimeError(
            "production requires YIELDOPS_API_KEY, YIELDOPS_API_KEYS_JSON, or YIELDOPS_METRICS_API_KEY"
        )
    return APIAccessPolicy(
        tuple(principals),
        allow_anonymous=not principals and normalized_environment != "production",
    )


def verify_bearer_key(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None,
    access_policy: APIAccessPolicy,
    required_role: str | None = None,
) -> APIPrincipal | None:
    """Authenticate a caller and optionally require a specific role."""
    if request.url.path == "/health":
        return None
    if access_policy.allow_anonymous:
        return APIPrincipal("local-development", b"", API_ROLES)

    supplied = credentials.credentials if credentials is not None else ""
    supplied_digest = hashlib.sha256(supplied.encode("utf-8")).digest()
    matched: APIPrincipal | None = None
    for principal in access_policy.principals:
        is_match = hmac.compare_digest(supplied_digest, principal.token_sha256)
        if is_match:
            matched = principal
    if matched is None:
        raise HTTPException(
            status_code=401,
            detail="valid bearer credentials are required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    request.state.api_subject = matched.subject
    if required_role is not None and required_role not in matched.roles:
        raise HTTPException(status_code=403, detail="caller lacks the required role")
    return matched
