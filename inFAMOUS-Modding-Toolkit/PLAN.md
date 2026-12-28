# Empire City extraction plan

## Findings
The staged disc PARAM.SFO identifies BCUS98119, APP_VER 01.00 and VERSION 02.00. The isolated installed data reports VERSION 01.00. Keep both fields in comparisons.

STATUS.json covers 80 catalogue rows. workspace.json records 154 supporting files including scripts, vendor modules and package metadata. Checks covered the research folders, selected Windows uninstall records, executable search paths, Python 3.14 distribution metadata and known portable locations. Absence here cannot rule out another environment. The two GhidraMCP JARs have identical hashes. Leave both in place. The old RPCS3 executable, Ghidra archive sources and legacy XPP 1.1.1 ZIPs are archival. Keep them separate from active versions.

sources.json records URL responses and registry metadata. checks.json holds the source tree, checksums and alternative references. manager.json records release digests. HTTP success alone establishes neither publisher identity nor binary safety. Direct requests failed for HxD, Binutils, GDB, RPCS3, Blender and CMake. Alternative RPCS3 repository and Blender release evidence is recorded. Publisher, licensing and Windows compatibility remain incomplete for secondary entries. No verified Tiffsomniac distribution. Do not run install.ps1 for ID 33 because tools.json retains the supplied incorrect ID.

## Work order
1. Reuse XPP 2.41.0 and Blender 4.5.17. Run python -I -B probe.py here to repeat the staged A16 test. GLB header and JSON counts do not prove correct UVs or materials. Inspect mesh bounds, indices, texture associations and axes in Blender using a fresh output folder.
2. Use world_census.py, placement_probe.py, native_scene.py and inspect_rsx_transforms.py as references. Review write paths before running anything. Match three non-collinear landmarks against existing RSX captures and validate scale, axis order and handedness on a fourth. Keep candidate placements separate until confirmed.
3. Group candidate LODs by resource identity, material and transformed bounds. Compare triangle counts and near/far draws with the same camera direction. Texture mips and pack resolution alone cannot identify geometry LOD. Track collision independently.
4. Only if capture evidence is insufficient, request approval for RenderDoc x64 alone. Recheck installed copies, review the exact stable manifest under BaldurKarlsson.RenderDoc, publisher, MIT license, signature and SHA256 before installation. Use only the official release and isolated RPCS3. Verify one offline frame capture before relying on draw data. Roll back via Windows installed apps, keeping research outside the install folder.
5. Trimesh and Construct were absent in the checked interpreter. Defer until a specific validation or parsing task requires them. Use a separate environment after approval. Skip Mod Manager for read-only analysis.

No installer was run. Audit scripts describe this snapshot and may overwrite audit results if rerun. Preserve the snapshot before refreshing. No original archive writes or new runtime capture occurred.
