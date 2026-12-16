"""Parse the few TPM 2.0 structures a quote check needs.

Only what the example uses is supported: ECC P-256 attestation keys, ECDSA with
SHA-256, and the SHA-256 PCR bank. Anything else raises
:class:`MalformedStructure`, so an unsupported input is never read as a valid
one. Field layouts follow the TCG TPM 2.0 Library Specification, Part 2.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

TPM_GENERATED_VALUE = 0xFF544347
TPM_ST_ATTEST_QUOTE = 0x8018
TPM_ALG_SHA256 = 0x000B
TPM_ALG_NULL = 0x0010
TPM_ALG_ECDSA = 0x0018
TPM_ALG_ECC = 0x0023
TPM_ECC_NIST_P256 = 0x0003

ATTR_FIXED_TPM = 0x00000002
ATTR_FIXED_PARENT = 0x00000010
ATTR_SENSITIVE_DATA_ORIGIN = 0x00000020
ATTR_RESTRICTED = 0x00010000
ATTR_DECRYPT = 0x00020000
ATTR_SIGN = 0x00040000

# The private part was created in this TPM and cannot leave it, and the key signs
# only structures the TPM built itself. Without "restricted", the key's holder
# could ask the TPM to sign a quote forged in software.
AK_REQUIRED = ATTR_FIXED_TPM | ATTR_FIXED_PARENT | ATTR_SENSITIVE_DATA_ORIGIN | ATTR_RESTRICTED | ATTR_SIGN


class MalformedStructure(ValueError):
    """The bytes are not a structure this example supports."""


class _Reader:
    """Read big-endian TPM fields and refuse to run past the end."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        self._pos = 0

    def take(self, size: int) -> bytes:
        """Return the next ``size`` bytes."""
        chunk = self._data[self._pos : self._pos + size]
        if len(chunk) != size:
            raise MalformedStructure("structure is truncated")
        self._pos += size
        return chunk

    def uint(self, size: int) -> int:
        """Return the next ``size`` bytes as an unsigned integer."""
        return int.from_bytes(self.take(size), "big")

    def sized(self) -> bytes:
        """Return the contents of a TPM2B field."""
        return self.take(self.uint(2))

    def expect(self, size: int, value: int, what: str) -> None:
        """Read an integer and require one value."""
        found = self.uint(size)
        if found != value:
            raise MalformedStructure(f"{what} is {found:#x}, expected {value:#x}")

    def finish(self) -> None:
        """Require that every byte was consumed."""
        if self._pos != len(self._data):
            raise MalformedStructure("structure has trailing bytes")


@dataclass(frozen=True)
class AttestationKey:
    """A parsed attestation key and its TPM name."""

    public_key: ec.EllipticCurvePublicKey
    name: bytes


@dataclass(frozen=True)
class Quote:
    """The fields of a quote that the check uses."""

    extra_data: bytes
    pcrs: tuple[int, ...]
    pcr_digest: bytes


def parse_attestation_key(public: bytes) -> AttestationKey:
    """Parse a TPM2B_PUBLIC and require the properties of an attestation key."""
    outer = _Reader(public)
    area = outer.sized()
    outer.finish()

    reader = _Reader(area)
    reader.expect(2, TPM_ALG_ECC, "key type")
    reader.expect(2, TPM_ALG_SHA256, "name algorithm")
    attributes = reader.uint(4)
    if attributes & AK_REQUIRED != AK_REQUIRED or attributes & ATTR_DECRYPT:
        raise MalformedStructure(f"key attributes {attributes:#x} are not those of an attestation key")
    reader.sized()  # authPolicy
    reader.expect(2, TPM_ALG_NULL, "symmetric algorithm")
    reader.expect(2, TPM_ALG_ECDSA, "signing scheme")
    reader.expect(2, TPM_ALG_SHA256, "signing hash")
    reader.expect(2, TPM_ECC_NIST_P256, "curve")
    reader.expect(2, TPM_ALG_NULL, "key derivation scheme")
    x, y = int.from_bytes(reader.sized(), "big"), int.from_bytes(reader.sized(), "big")
    reader.finish()
    try:
        key = ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()
    except ValueError as error:
        raise MalformedStructure("key is not a point on the curve") from error
    return AttestationKey(public_key=key, name=TPM_ALG_SHA256.to_bytes(2, "big") + hashlib.sha256(area).digest())


def parse_signature(signature: bytes) -> bytes:
    """Convert a TPMT_SIGNATURE into the DER form ``cryptography`` verifies."""
    reader = _Reader(signature)
    reader.expect(2, TPM_ALG_ECDSA, "signature algorithm")
    reader.expect(2, TPM_ALG_SHA256, "signature hash")
    r, s = int.from_bytes(reader.sized(), "big"), int.from_bytes(reader.sized(), "big")
    reader.finish()
    return encode_dss_signature(r, s)


def parse_quote(attest: bytes) -> Quote:
    """Parse a TPMS_ATTEST that holds a quote over the SHA-256 PCR bank."""
    reader = _Reader(attest)
    reader.expect(4, TPM_GENERATED_VALUE, "magic")
    reader.expect(2, TPM_ST_ATTEST_QUOTE, "attestation type")
    reader.sized()  # qualifiedSigner
    extra_data = reader.sized()
    reader.take(8 + 4 + 4 + 1)  # clock, resetCount, restartCount, safe
    reader.take(8)  # firmwareVersion
    reader.expect(4, 1, "number of PCR banks")
    reader.expect(2, TPM_ALG_SHA256, "PCR bank")
    bitmap = reader.take(reader.uint(1))
    pcr_digest = reader.sized()
    reader.finish()
    pcrs = tuple(index for index in range(len(bitmap) * 8) if bitmap[index // 8] >> (index % 8) & 1)
    return Quote(extra_data=extra_data, pcrs=pcrs, pcr_digest=pcr_digest)
