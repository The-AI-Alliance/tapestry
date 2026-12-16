"""What the auditor records, what is published, and what a node sends."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DIGEST_SIZE = 32
PCR_COUNT = 24


@dataclass(frozen=True)
class MeasuredEvent:
    """One measurement: ``digest`` was extended into ``pcr``.

    ``name`` is a label for people. The TPM does not measure it, so nothing is
    decided from it.
    """

    pcr: int
    digest: bytes
    name: str

    def __post_init__(self) -> None:
        if not isinstance(self.pcr, int) or not 0 <= self.pcr < PCR_COUNT:
            raise ValueError(f"PCR index {self.pcr!r} is out of range")
        if len(self.digest) != DIGEST_SIZE:
            raise ValueError(f"digest of event {self.name!r} is not {DIGEST_SIZE} bytes")

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> MeasuredEvent:
        """Build an event from its JSON form."""
        return cls(pcr=data["pcr"], digest=bytes.fromhex(data["digest"]), name=str(data["name"]))


@dataclass(frozen=True)
class Enrollment:
    """What an auditor records about a node during the inspection at its site.

    ``ak_public`` goes in only after the TPM holding ``ek_name`` has proved, by
    activating a credential, that it also holds this attestation key.
    """

    node_id: str
    site: str
    ek_name: bytes
    ak_public: bytes

    @classmethod
    def load(cls, path: Path) -> Enrollment:
        """Read an enrollment record."""
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            node_id=data["node_id"],
            site=data["site"],
            ek_name=bytes.fromhex(data["ek_name"]),
            ak_public=bytes.fromhex(data["ak_public"]),
        )


@dataclass(frozen=True)
class ReferenceValues:
    """The published measurements of one approved node configuration."""

    events: tuple[MeasuredEvent, ...]

    def __post_init__(self) -> None:
        if not self.events:
            raise ValueError("reference values are empty, so every node would match them")

    @property
    def pcrs(self) -> tuple[int, ...]:
        """The PCRs a quote has to cover."""
        return tuple(sorted({event.pcr for event in self.events}))

    @classmethod
    def load(cls, path: Path) -> ReferenceValues:
        """Read published reference values."""
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(events=tuple(MeasuredEvent.from_json(event) for event in data["events"]))


@dataclass(frozen=True)
class Evidence:
    """What a node sends: a quote, its signature, and the event log behind it."""

    node_id: str
    attest: bytes
    signature: bytes
    event_log: tuple[MeasuredEvent, ...]

    @classmethod
    def load(cls, path: Path) -> Evidence:
        """Read evidence sent by a node."""
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            node_id=data["node_id"],
            attest=bytes.fromhex(data["attest"]),
            signature=bytes.fromhex(data["signature"]),
            event_log=tuple(MeasuredEvent.from_json(event) for event in data["event_log"]),
        )
