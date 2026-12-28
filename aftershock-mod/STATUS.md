# Aftershock implementation status

## Empire City checkpoint | 2026-12-25

Empire_Selectors_99.blend reopened. Native mask and threshold logic traced. 10,506 unique non-calibration matches, 561 remaining surface samples and 34 passing tests. Temporary headless Ghidra MCP verified on the copied project. [Native selectors](research/EC_REPORT.md)

## Historical record - previous priorities suspended


## Manual baseline — 2026-12-21

The user confirmed isolated PID 38296 running BCUS98119 on RPCS3 0.0.44-20684 with Vulkan. The screenshot shows waterfront gameplay and the original white PRIVATE PARKING sign. After play, both archives matched the protected hashes and the verifier detected no isolated process. Five-minute stability remains unreported.

## RPCS3 workflow restart — 2026-12-03

Prepared the existing portable RPCS3 copy as the clean gameplay-test environment. Restored its general and BCUS98119 configuration files from the normal install after preserving the prior detailed-trace versions under `backups/isolated-runtime-pre-clean-20261203/`. The isolated install1/install2 archives still match protected original SHA-256 fingerprints; the original installation and disc were not modified. Existing research, Blender assets, backups, isolated saves, and logs remain present. Added a visible launcher with executable-path identification and a report of archive hashes, process path, and isolated-log metadata. Preview, config, save-layout, and archive checks pass. A fresh gameplay session was not run, so repeatable gameplay is ready but not newly verified. Follow [the gameplay test procedure](tools/GAMEPLAY-TEST.md). No collision investigation or new reverse engineering was done.

## C18 loader follow-up — 2026-12-03

Reused the existing targeted Ghidra trace: caller `0x000a8198` validates PACK v8 through `FUN_00199a60`, then uses shared-list registration helpers. The linked objects are not proved to be merged-physics hulls. Verified normal and isolated archive hashes and six save-file hashes against recorded originals; restored the temporary profile and pristine input selection. The separate lamp approach was not reproducible, so no hull modification or platform standing is claimed. See [C18 collision findings](blackwater/docs/C18_STANDALONE_COLLISION.md).

## Blackwater v0.3.5 — C18 native collision experiment

Located the native trash-bag hull under the waterfront timber brace and lowered it by 120 native units in one isolated install2 candidate. The 96-byte XPP diff is confined to the hull’s vertex heights, plane distances and center height. The original and patched archives both let Cole reach the open boardwalk, and the close-up runs did not isolate the pile’s collision from the adjacent bracing. The physical effect and custom-platform support remain unverified. The original archive and input profile were restored and hash-verified. [Experiment and evidence](blackwater/docs/C18_COLLISION_V035.md)

## Blackwater v0.3.3 — Blender mesh rendered in-game

A Blender pentagonal prism replaced the C18 pedestal within its existing 106-vertex and 264-index allocation. RPCS3 drew the 16 custom triangles in live gameplay. Cole walked through the prism's front face without jumping. The old pedestal's precise collision boundary remains unverified. The isolated archive and temporary input profile were restored. [Experiment and evidence](blackwater/docs/C18_BLENDER_REPLACEMENT.md)

## Blackwater v0.3.3 — first verified visible native geometry edit

Projection from captured vertex shader constants located the waterfront concrete pedestal in C18 section 1510800. Scaling its 106 render vertices to 25% exposed the brick behind it in live RPCS3 gameplay. A fresh capture matched the edited position and original index buffers. The pedestal returned after the isolated archive was restored and hash-verified. The earlier `building_2` experiment remains visually inconclusive. [Experiment, matrices and screenshots](blackwater/docs/NATIVE_GEOMETRY_V033.md)

## Blackwater v0.3.2 — first verified visual modification

An isolated install2 patch changed the waterfront PRIVATE PARKING sign to a checkerboard in live RPCS3 gameplay on two boots. The original white sign returned after restoring the archive, verified at the same default camera. Guest file traces and the visible change establish the installed C18 archive as the active source for this test. The experiment verifies a texture replacement. The sign's exact vertex stream, custom mesh replacement and Blackwater integration remain open. Both normal archives match their original hashes. [Technical report](blackwater/docs/VISUAL_CONFIRMATION_V032.md)

The highlighted broken bridge is Blackwater's preferred connection. The proposed crossing uses Cole's cable grind and glide with intermediate platforms. Its native bridge resource, coordinates and collision remain to be measured. [Bridge design](blackwater/docs/BRIDGE_CONNECTION.md)

## Blackwater v0.3.1 — resource identification

An actual RSX gameplay capture now correlates native vertex bytes and exact index buffers with draw-end commands for 116 source sections (7 A16, 109 A32). Sixteen sections from the earlier A32 merged experiment meet this stronger data-to-command test. It does not identify their visible pixels or prove which archive supplied the data. Streamed hashing confirms that the disc ISO contains exact original copies of both installed archives; runtime source precedence remains unresolved.

A local searchable resource browser contains 25,694 metadata rows and 444 raw section previews. A separate native Blender diagnostic contains 71 raw A32 merged sections and 881 candidate markers; complete world placement remains unverified. Twenty-four automated tests pass. No speculative patch was installed; both game archives remain original. See [resource identification evidence and blockers](blackwater/docs/RESOURCE_IDENTIFICATION_V031.md). None of the full v0.3.1 success criteria is claimed complete yet.

## Blackwater v0.3 — runtime investigation checkpoint

Two isolated A32 edits were built, audited, installed and observed in live RPCS3 gameplay: a candidate building translation and a 71-section merged-geometry lift. Neither produced a clearly visible change. **The v0.3 minimum success criterion remains unmet.** The developer's hex-cell diagram suggested A32, but the retail cell-to-location binding is unverified. Open-file evidence confirms RPCS3 opened the candidate archive path, not that it drew the edited resource. Bounded memory probes found no matching signatures in the selected mappings.

The experimental native editor supports inspection and isolated fixed-record translation/basis edits; twelve automated tests passed. Duplication, custom geometry, collision, climbing and fourth-island registration remain unverified. Both installed archives are now restored to protected original SHA-256 hashes. Existing Blender island projects were preserved. See [the v0.3 report](blackwater/docs/INTEGRATION_V03.md) and `reports/v0.3.0/comparison.html` for actual screenshots and blockers. Earlier status sections below describe historical checkpoints; their installed-state and controller-selection statements are not current.

## Blackwater v0.2 — development checkpoint

The preserved island, a separate three-building technical street, six-asset Blender library and render are saved in `blackwater/build/v0.2.0/`. Archive analysis found 25,694 recognized static sections across 111 cells. A strict counted-record parser accepts 97 cells containing 49,804 candidate placement records. Scene translation/basis candidates and a constrained original Blender quad conversion pass offline audits. Eighteen automated tests and eight reopened-project checks pass.

The A16 render-shift archive reached live gameplay, but its visual change remains inconclusive. **No custom world object, collision, climbing or fourth island is verified.** The render-shift archive remains installed at the last fingerprint check; the protected original backup and guarded restore command are documented in [the v0.2 report](blackwater/docs/INTEGRATION_V02.md). The user requested file analysis only after the desktop was found locked; no further UI work or deployments followed that request.

## Blackwater v0.1.0 — Blender prototype

An actual island project, reusable generator, Blender sidebar editor, GLB/map/road/collision exports and four rendered previews are available in [blackwater](blackwater/README.md). Six districts, 89 generated building lots plus landmark compounds, a damaged bridge, power station and underground research rooms are modeled. Eight layout tests, eleven reopened-scene checks and independent GLB reimport passed. This is a standalone authoring milestone; the island has not been imported into RPCS3. See [integration findings](blackwater/docs/INTEGRATION_REPORT.md) for blockers.

Disc metadata now confirms BCUS98119, APP_VER 01.00 and disc VERSION 02.00. Neon's dimensions and native fourth-island streaming remain unverified; current island scale is provisional. No game files were modified for this milestone.

## Milestone results

| Requested milestone | Current result |
|---|---|
| Visible Blackwater sign change | Artwork and native package built; installed archive reached live gameplay. Actual sign appearance and orientation remain unverified. This milestone is incomplete. |
| Environment editing | Offline static mesh export, reimport, and bounded vertex edit passed. Collision, lighting, world placement, and enemy placement remain unverified. |
| Playable dock encounter | Not implemented; needs writable triggers, spawns, and objectives. |
| Mission progression and saving | Not implemented; compiled samples inspected, but no verified mission/checkpoint writer is available in the installed toolkit. |
| Dead Current story mission | Designed in the bible; not installed or playable. |

## Asset and runtime results

- Confirmed original inFAMOUS, US title ID BCUS98119, and the registered disc image.
- Installed-data VERSION is 01.00; executable patch version has not been verified.
- Read 492 install1 entries and 1,804 install2 entries. A16 contains 90 exported textures.
- Built a Blackwater quarantine sign as original vector-style primitives and lettering.
- Built an 8,865,464-byte A16 candidate with only texture 66 changed and no extra texture allocation.
- Rebuilt install1 and audited every decompressed entry: A16 changed, while the other 491 entries and manifest remained exact.
- Observed the original game reach live waterfront gameplay in RPCS3.
- Installed the audited candidate and observed live waterfront gameplay again. This proves boot and saved-scene compatibility, not sign appearance or full-game stability.
- Backed up the original archive, input settings, and inFAMOUS saves before testing.
- Restored the original install1 archive and verified its SHA-256 after testing. Patch candidates remain in staging.
- During testing the controller profile changed to SDL / Betop BFM 1. The restoration guard preserved that newer profile instead of overwriting it with the earlier Betop BFM 2 backup. Temporary keyboard controls are not the active profile.

## Environment investigation

A16 exposes 173 static sections. An existing four-vertex/two-triangle section was exported to GLB, reimported, and edited with a 0.05-unit GLB X translation. Twenty bytes changed, all within the selected vertex/bounds ranges. Package size and chunk/fixup tables stayed unchanged.

That geometry candidate was not deployed. Vertex editing does not establish collision, navigation, parkour grips, prefab transforms, lighting, or enemy placement. Those require separate format and runtime work.

The sign texture has OID 12790, corresponding to the candidate name WF_sign_0025.psd in the name table. A material-window scan found one possible reference in an UNBROKEN section. That is a heuristic reference, not a proved material binding or world location.

## Mission investigation

The installed archives contain 138 packages named as missions. Staged samples include the intro, transformers, A3 rooftop run, and A35 rooftop run. All parse as PACK v8 containers. Chunk tables and fixup counts are recorded; mission logic and source language have not been recovered.

The object-name manifest contains CID_Mission, CID_MissionStart, CID_MissionPersist, CID_EnemyTriggerVolume, and CID_PowerGrid. These are research leads, not decoded field layouts. The toolkit's compiler supports existing static-mesh topology and does not provide a mission compiler.

The root resource wrapper is identified consistently across all four samples: marker 0x228 at wrapper offset +0x10, and a global-name OID at +0x1c that matches the package stem using zero-based name-table indexing. Child wrappers expose names such as x_batsignal, ui_objective_timer, and ui_objective_counter. These observations establish resource identities, not the behavior of start/completion triggers. Some root arrays contain indirect addresses into the link segment; treating those addresses directly as name IDs would produce unrelated labels and is not a valid script decoder.

No guessed script format, fabricated game-memory address, or unused JSON mission file is presented as game integration.

### Next technical prerequisite

Decode one existing rooftop-run mission's root object, start trigger, objective sequence, and completion link. Prove a no-change binary round trip before editing an authored parameter. Then recover its persistence binding and test a separate mission copy. Use the transformer sample as the reference for power restoration.

The dock encounter and Dead Current depend on that missing engine-format support.

## Artifacts

| Artifact | Workspace location |
|---|---|
| Sign preview | assets/signs/blackwater-quarantine-preview.png |
| Native A16 candidate | staging/sign-patch/xpp/A16.xpp |
| Rebuilt install1 candidate | staging/sign-patch/archives/infamous1.psarc_s |
| Original backup | backups/pre-sign-test/ |
| Complete archive audit | reports/sign-archive-audit.json |
| Offline mesh edit evidence | reports/environment-edit-probe.json |
| Mission inventory | reports/resource-research.json |
| Four-sample mission comparison | reports/mission-sample-research.json |
| Sign trace | reports/sign-material-trace.json |
| Current archive, controls, and saves | reports/final-checkpoint.json |
| Exact-hash install/restore tool | tools/Set-ArchiveState.ps1 |

## Current installation and limits

The original install1 archive is restored. Mod tools have not overwritten save files. Backups remain available; differences caused by ordinary game/user activity are recorded rather than silently reverted.

Staged archives and exported retail assets remain local. A future distributable mod should contain original artwork, patch logic, and checksums rather than complete game archives.




