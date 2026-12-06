"""Read-only reader for Enshrouded 1.0 saves (.ksd, 'SV2C' container).

Layout (little endian), from kbsns/Enshrouded-server-save-edit-tools docs/SAVE_FORMAT.md:
  0x00 'SV2C', 0x08 u32 file size, 0x28 u32 section table offset (rel. to 0x28), 0x2c u32 count.
  Table entry (20 bytes): name_rel, name_len, offset, size, xxh3_64(block) & 0xffffffff.
  Each section starts with a 14-byte 'S2BH' header; byte 8 = type, byte 9 = 1 if body is zstd.
"""
from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from pathlib import Path

import xxhash
import zstandard


class SaveReadError(Exception):
    pass


@dataclass
class Section:
    name: str
    type: int
    compressed: bool
    body: bytes


def _h32(data: bytes) -> int:
    return xxhash.xxh3_64_intdigest(data) & 0xFFFFFFFF


def parse_bytes(raw: bytes) -> dict[str, Section]:
    if raw[:4] != b"SV2C":
        raise SaveReadError("not an SV2C save")
    if struct.unpack_from("<I", raw, 8)[0] != len(raw):
        raise SaveReadError("file size mismatch (save still being written?)")
    tab = 0x28 + struct.unpack_from("<I", raw, 0x28)[0]
    count = struct.unpack_from("<I", raw, 0x2C)[0]
    out: dict[str, Section] = {}
    dctx = zstandard.ZstdDecompressor()
    for i in range(count):
        at = tab + 20 * i
        name_at = at + struct.unpack_from("<I", raw, at)[0]
        name_len, off, size, h = struct.unpack_from("<4I", raw, at + 4)
        block = raw[off:off + size]
        if len(block) != size or block[:4] != b"S2BH" or _h32(block) != h:
            raise SaveReadError(f"section {i} failed its checksum (save still being written?)")
        name = raw[name_at:name_at + name_len].decode("utf-8", "replace")
        body = block[14:]
        if block[9] == 1:
            body = dctx.decompressobj().decompress(body)
        out[name] = Section(name, block[8], block[9] == 1, bytes(body))
    return out


def read_save(path: Path, retries: int = 5, delay: float = 0.4) -> dict[str, Section]:
    """Read a save without locking it; retry while the game is mid-write."""
    last: Exception | None = None
    for _ in range(retries):
        try:
            return parse_bytes(Path(path).read_bytes())
        except (SaveReadError, OSError, struct.error, zstandard.ZstdError) as e:
            last = e
            time.sleep(delay)
    raise SaveReadError(f"{path}: {last}")
