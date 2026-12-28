"""Stage a downward translation of one C18 trash-bag collision hull."""

import hashlib
import json
import math
import shutil
import struct
import zlib

from prepare_isolated_runtime import EXPECTED, sha
from world_census import ROOT, parse_xpp
from infamous_xpp_textures.psarc import extract_entry, read_toc


ENTRY = "/C18.xpp"
RECORD = 0x1910
VERTICES = 0xB1E80
PLANES = 0xB2080
HEIGHT_DELTA = -120.0


def translate_hull(raw):
    xpp = parse_xpp(raw, len(raw))
    base = xpp.data_offset
    chunk = xpp.chunks[0]
    if (chunk.offset, chunk.size, chunk.type_tag) != (0, 0x103800, 0x01100000):
        raise ValueError("Unexpected C18 physics chunk")
    if struct.unpack_from(">II", raw, base + 0x220) != (0x250, 106):
        raise ValueError("Unexpected C18 physics record array")
    record = struct.unpack_from(">28I", raw, base + RECORD)
    if (record[4], record[5], record[11], record[12], record[14], record[23]) != (
        VERTICES, 12, 1, PLANES, 14, 0x4A5C
    ):
        raise ValueError("Unexpected trash-bag hull record")

    vertices = tuple(struct.unpack_from(">3f", raw, base + VERTICES + i * 12) for i in range(12))
    candidate = bytearray(raw)
    fields = [base + RECORD + 8]
    for i, (_, _, z) in enumerate(vertices):
        offset = base + VERTICES + i * 12 + 8
        struct.pack_into(">f", candidate, offset, z + HEIGHT_DELTA)
        fields.append(offset)
    for i in range(14):
        offset = base + PLANES + i * 16
        nx, ny, nz, distance = struct.unpack_from(">4f", raw, offset)
        if abs(math.hypot(nx, ny, nz) - 1) > 0.001:
            raise ValueError("Expected a unit plane normal")
        if min(abs(nx*x + ny*y + nz*z - distance) for x, y, z in vertices) > 0.001:
            raise ValueError("Plane has no supporting vertex")
        struct.pack_into(">f", candidate, offset + 12, distance + nz * HEIGHT_DELTA)
        fields.append(offset + 12)
    center_z, = struct.unpack_from(">f", raw, fields[0])
    struct.pack_into(">f", candidate, fields[0], center_z + HEIGHT_DELTA)

    allowed = {position for offset in fields for position in range(offset, offset + 4)}
    changes = [i for i, (before, after) in enumerate(zip(raw, candidate, strict=True)) if before != after]
    if not changes or not set(changes) <= allowed or candidate[base + chunk.size:] != raw[base + chunk.size:]:
        raise ValueError("XPP changes escaped the one hull")
    check = parse_xpp(candidate, len(candidate))
    if check.chunks != xpp.chunks or check.fixups != xpp.fixups:
        raise ValueError("XPP container metadata changed")
    return bytes(candidate), changes, {
        "scope": "one C18.merged_phys hull",
        "resource_name": "wf_debris_trashbag_pile_cbj",
        "record_index_zero_based": 52,
        "record_payload_offset": RECORD,
        "xpp_data_offset": base,
        "vertex_payload_offset": VERTICES,
        "plane_payload_offset": PLANES,
        "vertex_count": len(vertices),
        "unit_planes_supported_by_vertices": 14,
        "source_bounds": [list(map(min, zip(*vertices))), list(map(max, zip(*vertices)))],
        "translation_native_units": [0, 0, HEIGHT_DELTA],
        "source_center_z": center_z,
        "candidate_center_z": center_z + HEIGHT_DELTA,
        "changed_xpp_bytes": len(changes),
        "allowed_float_file_offsets": sorted(fields),
    }


def replace_blocks(source, target, original, candidate, changes):
    info, entries, names, sizes = read_toc(source)
    if info["entry_size"] != 30 or info["compression"] != "zlib":
        raise ValueError("Unexpected PSARC format")
    if names.count(ENTRY) != 1:
        raise ValueError("C18 entry is missing or ambiguous")
    entry = entries[names.index(ENTRY) + 1]
    length = info["block_size"]
    if length != 65536 or entry["length"] != len(original):
        raise ValueError("Unexpected C18 PSARC allocation")

    edits = []
    for index in sorted({offset // length for offset in changes}):
        first = entry["zindex"]
        old_offset = entry["offset"] + sum(size or length for size in sizes[first:first + index])
        old_size = sizes[first + index] or length
        start = index * length
        packed = zlib.compress(candidate[start:start + length], 9)
        if len(packed) >= length or not sizes[first + index]:
            raise ValueError("Unexpected uncompressed block")
        edits.append((first + index, old_offset, old_size, packed))

    with source.open("rb") as src, target.open("xb") as dst:
        toc = bytearray(src.read(info["toc_length"]))
        for block_index, offset, old_size, packed in edits:
            start = (block_index - entry["zindex"]) * length
            src.seek(offset)
            if zlib.decompress(src.read(old_size)) != original[start:start + length]:
                raise ValueError("Compressed source block failed readback")
            struct.pack_into(">H", toc, 32 + len(entries) * 30 + 2 * block_index, len(packed))
        for i, row in enumerate(entries):
            shift = sum(len(packed) - size for _, offset, size, packed in edits if offset < row["offset"])
            if shift:
                start = 32 + i * 30 + 25
                toc[start:start + 5] = (row["offset"] + shift).to_bytes(5, "big")
        dst.write(toc)
        src.seek(len(toc))
        for _, offset, old_size, packed in edits:
            remaining = offset - src.tell()
            if remaining < 0:
                raise ValueError("Overlapping PSARC replacement blocks")
            while remaining > 0:
                part = src.read(min(remaining, 8 * 1024 * 1024))
                if not part:
                    raise ValueError("Short copy before replacement block")
                dst.write(part)
                remaining -= len(part)
            dst.write(packed)
            src.seek(offset + old_size)
        shutil.copyfileobj(src, dst, 8 * 1024 * 1024)
    new_info, _, new_names, _ = read_toc(target)
    if new_info != info or new_names != names or extract_entry(target, ENTRY) != candidate:
        raise ValueError("PSARC candidate failed targeted readback")
    return [{"archive_block": i, "source_file_offset": o, "before_bytes": s, "after_bytes": len(p)}
            for i, o, s, p in edits]


def main():
    backup = ROOT / "backups/pre-v03-test/archives/infamous2.psarc_s"
    target = ROOT / (
        "staging/v0.3.2/rpcs3-isolated/dev_hdd0/game/BCUS98119/"
        "USRDIR/cache/psarc/install2/infamous2.psarc_s"
    )
    if sha(backup) != EXPECTED[2] or sha(target) != EXPECTED[2]:
        raise ValueError("Original install2 archive fingerprint mismatch")
    raw = extract_entry(backup, ENTRY)
    if raw != (ROOT / "staging/v0.3.2/C18/original/C18.xpp").read_bytes():
        raise ValueError("Unexpected C18 reference")
    candidate, changes, report = translate_hull(raw)

    directory = ROOT / "staging/v0.3.5/c18-trash-bag-collision"
    directory.mkdir(parents=True, exist_ok=False)
    archive = directory / backup.name
    report["psarc_blocks"] = replace_blocks(backup, archive, raw, candidate, changes)
    report["original_xpp_sha256"] = hashlib.sha256(raw).hexdigest()
    report["candidate_xpp_sha256"] = hashlib.sha256(candidate).hexdigest()
    (directory / "edit.json").write_text(json.dumps(report, indent=2) + "\n")
    contract = {
        "status": "offline-audit-pass",
        "archive_slot": 2,
        "source": str(target),
        "backup": str(backup),
        "candidate": str(archive),
        "original_sha256": EXPECTED[2],
        "candidate_sha256": sha(archive),
        "changed_entries": [ENTRY],
        "audit_scope": "Targeted C18 readback and PSARC table; other blocks copied verbatim",
        "runtime_verified": False,
    }
    (directory / "deployment-contract.json").write_text(json.dumps(contract, indent=2) + "\n")
    print(json.dumps(contract, indent=2))


if __name__ == "__main__":
    main()
