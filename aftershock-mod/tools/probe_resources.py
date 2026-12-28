"""Record observed texture IDs and mission package structure without editing them."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "vendor/infamous-xpp-textures/src"))


def main():
    from infamous_xpp_textures.heap import read_records
    from infamous_xpp_textures.mesh import find_mesh_sections
    from infamous_xpp_textures.xpp import parse_xpp

    names = (PROJECT / "staging/disc-files/PS3_GAME/USRDIR/cache/oid_manifest.txt").read_text(encoding="utf-8", errors="replace").splitlines()
    retail = (PROJECT / "staging/A16/original/A16.xpp").read_bytes()
    parsed = parse_xpp(retail, len(retail))
    textures = []
    for record in read_records(retail, parsed):
        oid = struct.unpack_from(">I", record.raw, 0x20)[0]
        textures.append({"index": record.index, "oid": oid, "width": record.width, "height": record.height,
                         "manifest_zero_based_candidate": names[oid] if oid < len(names) else None,
                         "manifest_one_based_candidate": names[oid - 1] if 0 < oid <= len(names) else None})
    package = PROJECT / "staging/msn_jb_intro.sprig/original/msn_jb_intro.sprig.xpp"
    data = package.read_bytes()
    mission = parse_xpp(data, len(data))
    inventory = json.loads((PROJECT / "reports/game-inventory.json").read_text())
    missions = [{"archive": Path(archive["path"]).name, "entry": name} for archive in inventory["archives"] for name in archive["entries"] if name.lower().startswith("/msn_") and name.lower().endswith(".sprig.xpp")]
    labels = [{"line_1_based": index + 1, "label": name} for index, name in enumerate(names)
              if name.startswith("CID_") and re.search(r"Mission|Trigger|Persist|PowerGrid|Spawn|Checkpoint|Phys", name)]
    script_snippets = re.findall(rb"[\x20-\x7e]{8,}", data)
    report = {
        "texture_oid_mapping": {"status": "candidate-index-conventions-only", "textures": textures},
        "a16_static_sections": len(find_mesh_sections(retail, parsed)),
        "mission_packages": missions, "mission_package_count": len(missions),
        "observed_engine_labels": labels,
        "intro_package": {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                          "format": "PACK v8", "chunks": mission.chunk_count,
                          "chunk_type_counts": {hex(k): v for k, v in Counter(c.type_tag for c in mission.chunks).items()},
                          "printable_strings_preview": [s.decode() for s in script_snippets[:30]]},
        "capabilities": {"read_archive": True, "replace_texture_offline": True, "edit_static_vertices_offline": True,
                         "compile_mission_graph": False, "create_trigger": False, "change_enemy_spawn": False,
                         "edit_collision": False, "extend_save_schema": False},
        "interpretation": "Names identify research leads. They do not prove field layouts, editable scripts, a mission compiler, or a playable new encounter.",
    }
    (PROJECT / "reports/resource-research.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"mission_package_count": len(missions), "a16_static_sections": report["a16_static_sections"],
                      "sign_texture": textures[66], "engine_labels": len(labels), "intro_package": report["intro_package"]}, indent=2))


if __name__ == "__main__":
    main()
