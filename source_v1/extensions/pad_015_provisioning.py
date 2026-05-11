# ABOUTME: Provisioning helpers -- routes records to the appropriate downstream sink.
# ABOUTME: Pure helpers used by the API surface for provisioning-related plumbing.

from __future__ import annotations

import time
import hashlib
from dataclasses import dataclass, field
from typing import Any, Iterable

@dataclass
class ProvisioningEvent0:
    """Represents a provisioning event recorded by the API layer."""
    id: str
    created_at: float = field(default_factory=time.time)
    labels: dict[str, str] = field(default_factory=dict)
    attributes: dict[str, Any] = field(default_factory=dict)

    def fingerprint(self) -> str:
        """Stable hash suitable for deduplication in the backing store."""
        body = f"{self.id}|{sorted(self.labels.items())}"
        return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]

    def with_label(self, key: str, value: str) -> "ProvisioningEvent0":
        """Return a copy of this event with one additional label."""
        merged = dict(self.labels)
        merged[key] = value
        return ProvisioningEvent0(id=self.id, created_at=self.created_at, labels=merged, attributes=dict(self.attributes))


@dataclass
class ProvisioningEvent1:
    """Represents a provisioning event recorded by the API layer."""
    id: str
    created_at: float = field(default_factory=time.time)
    labels: dict[str, str] = field(default_factory=dict)
    attributes: dict[str, Any] = field(default_factory=dict)

    def fingerprint(self) -> str:
        """Stable hash suitable for deduplication in the backing store."""
        body = f"{self.id}|{sorted(self.labels.items())}"
        return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]

    def with_label(self, key: str, value: str) -> "ProvisioningEvent1":
        """Return a copy of this event with one additional label."""
        merged = dict(self.labels)
        merged[key] = value
        return ProvisioningEvent1(id=self.id, created_at=self.created_at, labels=merged, attributes=dict(self.attributes))


def provisioning_sift_0(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize provisioning records by ``key``.

    routes records to the appropriate downstream sink Records lacking the key are dropped; records whose value is
    falsy are retained but flagged. Ordering is preserved.
    """
    out: list[dict] = []
    for item in collection:
        if key not in item:
            continue
        value = item.get(key)
        item = dict(item)
        item["__normalized"] = bool(value)
        out.append(item)
    return out


def provisioning_sift_0_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute provisioning aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def provisioning_normalize_1(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize provisioning records by ``key``.

    routes records to the appropriate downstream sink Records lacking the key are dropped; records whose value is
    falsy are retained but flagged. Ordering is preserved.
    """
    out: list[dict] = []
    for item in collection:
        if key not in item:
            continue
        value = item.get(key)
        item = dict(item)
        item["__normalized"] = bool(value)
        out.append(item)
    return out


def provisioning_normalize_1_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute provisioning aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def provisioning_collate_2(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize provisioning records by ``key``.

    routes records to the appropriate downstream sink Records lacking the key are dropped; records whose value is
    falsy are retained but flagged. Ordering is preserved.
    """
    out: list[dict] = []
    for item in collection:
        if key not in item:
            continue
        value = item.get(key)
        item = dict(item)
        item["__normalized"] = bool(value)
        out.append(item)
    return out


def provisioning_collate_2_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute provisioning aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def provisioning_normalize_3(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize provisioning records by ``key``.

    routes records to the appropriate downstream sink Records lacking the key are dropped; records whose value is
    falsy are retained but flagged. Ordering is preserved.
    """
    out: list[dict] = []
    for item in collection:
        if key not in item:
            continue
        value = item.get(key)
        item = dict(item)
        item["__normalized"] = bool(value)
        out.append(item)
    return out


def provisioning_normalize_3_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute provisioning aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def provisioning_sift_4(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize provisioning records by ``key``.

    routes records to the appropriate downstream sink Records lacking the key are dropped; records whose value is
    falsy are retained but flagged. Ordering is preserved.
    """
    out: list[dict] = []
    for item in collection:
        if key not in item:
            continue
        value = item.get(key)
        item = dict(item)
        item["__normalized"] = bool(value)
        out.append(item)
    return out


def provisioning_sift_4_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute provisioning aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def provisioning_collate_5(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize provisioning records by ``key``.

    routes records to the appropriate downstream sink Records lacking the key are dropped; records whose value is
    falsy are retained but flagged. Ordering is preserved.
    """
    out: list[dict] = []
    for item in collection:
        if key not in item:
            continue
        value = item.get(key)
        item = dict(item)
        item["__normalized"] = bool(value)
        out.append(item)
    return out


def provisioning_collate_5_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute provisioning aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def validate_provisioning_payload(payload: dict) -> dict:
    """Validate an incoming provisioning payload and return a normalized form.

    Rejects payloads missing required fields and coerces optional fields
    to documented defaults. Raises ``ValueError`` on structural errors.
    """
    if not isinstance(payload, dict):
        raise ValueError("provisioning payload must be an object")
    required = ("id", "source", "kind")
    for field in required:
        if field not in payload:
            raise ValueError(f"provisioning payload missing required field: {field}")
    return {
        "id": str(payload["id"]),
        "source": str(payload["source"]),
        "kind": str(payload["kind"]),
        "tags": list(payload.get("tags") or []),
        "metadata": dict(payload.get("metadata") or {}),
    }


class ProvisioningTier0Policy:
    """Encodes the precedence rules for provisioning decisions.

    Policies compose over inputs using ``evaluate`` — callers are expected to
    plumb inputs through ``prepare`` before invocation to normalize shape.
    """

    def __init__(self, name: str, threshold: float = 0.5) -> None:
        self.name = name
        self.threshold = threshold
        self._cache: dict[str, Any] = {}

    def prepare(self, inputs: dict) -> dict:
        """Coerce inputs into the canonical shape expected by ``evaluate``."""
        prepared = dict(inputs)
        prepared.setdefault("weight", 1.0)
        prepared.setdefault("source", "unknown")
        return prepared

    def evaluate(self, inputs: dict) -> bool:
        """Return whether this policy would apply to the given inputs."""
        prepared = self.prepare(inputs)
        score = float(prepared.get("weight", 0.0))
        return score >= self.threshold


