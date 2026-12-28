# Empire City reconstruction | BCUS98119

## Empire City checkpoint | 2026-12-24

The working pipeline now covers the regular grid, distant city, five textured cells and separate collision. Use [the updated results](research/EC_REPORT.md) and [validation](reports/empire/scene/draw_validation.json). The earlier 71-section plan below is retained for provenance.

Blackwater development is suspended. Preserve all research. Use staged originals and existing captures only. No archive scans or installs needed.

## Confirmed from existing evidence

- Disc APP_VER 01.00, VERSION 02.00. Under USRDIR/cache/psarc, install1/infamous1.psarc_s (492 entries) contains A16.xpp and EMPIRE.xpp. install2/infamous2.psarc_s (1,804 entries) contains A32.xpp and C18.xpp. Both matched disc hashes in the [comparison](reports/v0.3.1/disc-installed-archive-comparison.json). Reuse the [index](reports/v0.3.1/archive-resource-index.json).
- A/B/C numbered XPP packages contain chunked resources. Static sections expose vertex and index buffers, bounds, material offsets and OIDs. Resolve names via staging/disc-files/PS3_GAME/USRDIR/cache/oid_manifest.txt. XPP 2.41.0 supports GLB and PNG. A16 yielded 173 sections and 90 texture entries.
- [Scene census](reports/v0.2.0/scene-family-census.json) matched 97 of 111 samples. [Parser](tools/native_scene.py) reads the named 0x01100000 wrapper, marker 0x228, start/count/end at +0x28. Each 76-byte record has two big-endian OIDs at +0/+4 and 12 floats at +20. Nine resemble a basis and three a translation. A16 has 1,643 records. Semantics remain provisional.
- [A32 inventory](reports/v0.3.0/A32-target.json) lists 271 static sections and cites GDC 2010 slide 21 for the northeast Neon pier. [RSX matches](reports/v0.3.1/native-draw-proofs.json) link 109 A32 and seven A16 sections to draw commands via vertex and index data. Visibility remains uncertain.
- C18.xpp contains merged_phys PACK v8. The [parser](tools/parse_c18_merged_phys.py) reads 112-byte records referencing vertices and planes. [106 hull records](reports/c18-merged-phys-hulls.json) were parsed. EMPIRE.merged_phys is a named wrapper. Its layout and collision-to-render alignment remain unverified.
- [Trace](reports/v0.3.2/baseline-source-requests.json) records opens and seek/read requests including EMPIRE.xpp and C18.xpp. [EMPIRE probe](reports/v0.2.0/empire-reference-probe.json) found empire_rig and numeric cell OID matches. These do not establish registration, completed loads, unloads, adjacency, island assignments, streaming triggers or LOD thresholds.

## Shortest route to a positioned sector

1. Work on a fresh copy of [A32_raw_partial.blend](exports/v0.3.1/reconstruction/A32_raw_partial.blend). Its [verification](exports/v0.3.1/reconstruction/verification.json) records 71 raw sections and 881 candidate markers. The staged staging/v0.3.0/A32/original/A32.xpp SHA-256 matches the recorded source. Keep merged surfaces fixed and preserve native units.
2. Test [WF_BFP_G_1001](exports/v0.3.0/A32-WF_BFP_G_1001.glb) against scene record 870. Candidate translation is (-4773.3652, 161.4335, 0). Compare unchanged geometry, stored basis and transposed basis after accounting for GLB axis conversion. Avoid double transforms. Check foundation corners against pier surfaces. The prior translation experiment was inconclusive.
3. Match offsets to [draw states](reports/v0.3.2/a32-draw-states.json). Compare same-pass draws with a shared camera where recoverable. Clip matrices alone cannot establish world coordinates. Validate on multiple independent instances including a held-out landmark. Record residuals, winding and scale.
4. Only then instance resolved resources into a new blend. Track unresolved offsets and OIDs. Separate possible LOD variants until near/far draws confirm them. Label placement sector-local until an independently anchored adjacent boundary confirms origin, axes and units.
