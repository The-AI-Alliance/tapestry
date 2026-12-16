"""Build quotes signed by a key held in software.

The recorded fixtures cover what a TPM produces. These helpers cover what a TPM
would refuse to produce but an attacker might send: every field can be set, and
the signature is still valid.
"""

# pylint: disable=wrong-import-order

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from attested_contribution import Enrollment, Evidence, MeasuredEvent, ReferenceValues, binding
from attested_contribution.tpm import AK_REQUIRED, TPM_GENERATED_VALUE, TPM_ST_ATTEST_QUOTE
from attested_contribution.verifier import replay
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

NONCE = b"n" * 32
MANIFEST = b'{"round_num":1}'
EVENTS = (
    MeasuredEvent(0, hashlib.sha256(b"bootloader").digest(), "bootloader"),
    MeasuredEvent(4, hashlib.sha256(b"kernel").digest(), "kernel"),
    MeasuredEvent(14, hashlib.sha256(b"deny all").digest(), "egress policy"),
)
REFERENCE = ReferenceValues(EVENTS)
KEY = ec.generate_private_key(ec.SECP256R1())


def u16(value: int) -> bytes:
    """Encode a 16-bit field."""
    return value.to_bytes(2, "big")


def sized(data: bytes) -> bytes:
    """Encode a TPM2B field."""
    return u16(len(data)) + data


def public_area(key: ec.EllipticCurvePrivateKey = KEY, attributes: int = AK_REQUIRED) -> bytes:
    """Encode a TPM2B_PUBLIC for an ECDSA P-256 key."""
    point = key.public_key().public_numbers()
    fixed = u16(0x0023) + u16(0x000B) + attributes.to_bytes(4, "big") + sized(b"")
    scheme = u16(0x0010) + u16(0x0018) + u16(0x000B) + u16(0x0003) + u16(0x0010)
    return sized(fixed + scheme + sized(point.x.to_bytes(32, "big")) + sized(point.y.to_bytes(32, "big")))


ENROLMENT = Enrollment(node_id="node-a", site="test site", ek_name=b"", ak_public=public_area())


def attest(
    extra_data: bytes | None = None,
    pcrs: Sequence[int] = (0, 4, 14),
    magic: int = TPM_GENERATED_VALUE,
    kind: int = TPM_ST_ATTEST_QUOTE,
    events: tuple[MeasuredEvent, ...] = EVENTS,
) -> bytes:
    """Encode a TPMS_ATTEST whose PCR digest matches ``events``."""
    values = replay(events)
    bitmap = bytearray(3)
    for pcr in pcrs:
        bitmap[pcr // 8] |= 1 << (pcr % 8)
    digest = hashlib.sha256(b"".join(values[pcr] for pcr in pcrs)).digest()
    return (
        magic.to_bytes(4, "big")
        + u16(kind)
        + sized(b"signer")
        + sized(binding(NONCE, MANIFEST) if extra_data is None else extra_data)
        + bytes(17 + 8)
        + (1).to_bytes(4, "big")
        + u16(0x000B)
        + bytes([len(bitmap)])
        + bytes(bitmap)
        + sized(digest)
    )


def sign(data: bytes, key: ec.EllipticCurvePrivateKey = KEY) -> bytes:
    """Sign ``data`` and encode the result as a TPMT_SIGNATURE."""
    r, s = decode_dss_signature(key.sign(data, ec.ECDSA(hashes.SHA256())))
    return u16(0x0018) + u16(0x000B) + sized(r.to_bytes(32, "big")) + sized(s.to_bytes(32, "big"))


def evidence(data: bytes | None = None, events: tuple[MeasuredEvent, ...] = EVENTS) -> Evidence:
    """Return signed evidence, valid unless an argument says otherwise."""
    data = attest() if data is None else data
    return Evidence(node_id="node-a", attest=data, signature=sign(data), event_log=events)
