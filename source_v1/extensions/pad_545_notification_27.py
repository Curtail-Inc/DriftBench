# ABOUTME: Notification_27 helpers -- collects structured records from API handlers.
# ABOUTME: Pure helpers used by the API surface for notification_27-related plumbing.

from __future__ import annotations

import time
import hashlib
from dataclasses import dataclass, field
from typing import Any, Iterable

@dataclass
class Notification_27Entry0:
    """Represents a notification_27 entry recorded by the API layer."""
    id: str
    created_at: float = field(default_factory=time.time)
    labels: dict[str, str] = field(default_factory=dict)
    attributes: dict[str, Any] = field(default_factory=dict)

    def fingerprint(self) -> str:
        """Stable hash suitable for deduplication in the backing store."""
        body = f"{self.id}|{sorted(self.labels.items())}"
        return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]

    def with_label(self, key: str, value: str) -> "Notification_27Entry0":
        """Return a copy of this entry with one additional label."""
        merged = dict(self.labels)
        merged[key] = value
        return Notification_27Entry0(id=self.id, created_at=self.created_at, labels=merged, attributes=dict(self.attributes))


@dataclass
class Notification_27Entry1:
    """Represents a notification_27 entry recorded by the API layer."""
    id: str
    created_at: float = field(default_factory=time.time)
    labels: dict[str, str] = field(default_factory=dict)
    attributes: dict[str, Any] = field(default_factory=dict)

    def fingerprint(self) -> str:
        """Stable hash suitable for deduplication in the backing store."""
        body = f"{self.id}|{sorted(self.labels.items())}"
        return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]

    def with_label(self, key: str, value: str) -> "Notification_27Entry1":
        """Return a copy of this entry with one additional label."""
        merged = dict(self.labels)
        merged[key] = value
        return Notification_27Entry1(id=self.id, created_at=self.created_at, labels=merged, attributes=dict(self.attributes))


@dataclass
class Notification_27Entry2:
    """Represents a notification_27 entry recorded by the API layer."""
    id: str
    created_at: float = field(default_factory=time.time)
    labels: dict[str, str] = field(default_factory=dict)
    attributes: dict[str, Any] = field(default_factory=dict)

    def fingerprint(self) -> str:
        """Stable hash suitable for deduplication in the backing store."""
        body = f"{self.id}|{sorted(self.labels.items())}"
        return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]

    def with_label(self, key: str, value: str) -> "Notification_27Entry2":
        """Return a copy of this entry with one additional label."""
        merged = dict(self.labels)
        merged[key] = value
        return Notification_27Entry2(id=self.id, created_at=self.created_at, labels=merged, attributes=dict(self.attributes))


@dataclass
class Notification_27Entry3:
    """Represents a notification_27 entry recorded by the API layer."""
    id: str
    created_at: float = field(default_factory=time.time)
    labels: dict[str, str] = field(default_factory=dict)
    attributes: dict[str, Any] = field(default_factory=dict)

    def fingerprint(self) -> str:
        """Stable hash suitable for deduplication in the backing store."""
        body = f"{self.id}|{sorted(self.labels.items())}"
        return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]

    def with_label(self, key: str, value: str) -> "Notification_27Entry3":
        """Return a copy of this entry with one additional label."""
        merged = dict(self.labels)
        merged[key] = value
        return Notification_27Entry3(id=self.id, created_at=self.created_at, labels=merged, attributes=dict(self.attributes))


def notification_27_normalize_0(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize notification_27 records by ``key``.

    collects structured records from API handlers Records lacking the key are dropped; records whose value is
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


def notification_27_normalize_0_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute notification_27 aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def notification_27_sift_1(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize notification_27 records by ``key``.

    collects structured records from API handlers Records lacking the key are dropped; records whose value is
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


def notification_27_sift_1_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute notification_27 aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def notification_27_window_2(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize notification_27 records by ``key``.

    collects structured records from API handlers Records lacking the key are dropped; records whose value is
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


def notification_27_window_2_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute notification_27 aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def notification_27_window_3(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize notification_27 records by ``key``.

    collects structured records from API handlers Records lacking the key are dropped; records whose value is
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


def notification_27_window_3_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute notification_27 aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def notification_27_normalize_4(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize notification_27 records by ``key``.

    collects structured records from API handlers Records lacking the key are dropped; records whose value is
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


def notification_27_normalize_4_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute notification_27 aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def notification_27_sift_5(collection: Iterable[dict], key: str) -> list[dict]:
    """Filter and normalize notification_27 records by ``key``.

    collects structured records from API handlers Records lacking the key are dropped; records whose value is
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


def notification_27_sift_5_summary(collection: Iterable[dict]) -> dict[str, int]:
    """Compute notification_27 aggregate summary — used by the operations console.

    Returns per-bucket counts. Empty collections produce an empty dict.
    """
    totals: dict[str, int] = {}
    for item in collection:
        bucket = str(item.get("bucket", "default"))
        totals[bucket] = totals.get(bucket, 0) + 1
    return totals


def validate_notification_27_payload(payload: dict) -> dict:
    """Validate an incoming notification_27 payload and return a normalized form.

    Rejects payloads missing required fields and coerces optional fields
    to documented defaults. Raises ``ValueError`` on structural errors.
    """
    if not isinstance(payload, dict):
        raise ValueError("notification_27 payload must be an object")
    required = ("id", "source", "kind")
    for field in required:
        if field not in payload:
            raise ValueError(f"notification_27 payload missing required field: {field}")
    return {
        "id": str(payload["id"]),
        "source": str(payload["source"]),
        "kind": str(payload["kind"]),
        "tags": list(payload.get("tags") or []),
        "metadata": dict(payload.get("metadata") or {}),
    }


class Notification_27Tier0Policy:
    """Encodes the precedence rules for notification_27 decisions.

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


class Notification_27Tier1Policy:
    """Encodes the precedence rules for notification_27 decisions.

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


class Notification_27Tier2Policy:
    """Encodes the precedence rules for notification_27 decisions.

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


