# Verified findings

## Empire City checkpoint | 2026-12-24

EMPIRE supplies 99 regular centers and 12 exceptions. Nested proxy, component and link matrices predict 1,316 held-out draw commands across seven saved frames. A32 #870 is supported by independent proxy comparisons. The observed station fits C18 #568. [Structure catalogue](reports/empire/structures.json) · [Research report and commands](research/EC_REPORT.md)

## Historical record - previous priorities suspended


- 2026-12-21 manual run supersedes the pending setup note below. The isolated executable path, waterfront screenshot and post-run archive hashes confirm the clean visual baseline. [Run details](STATUS.md)

- RPCS3 restart setup: the portable test copy has pristine install1/install2 archive hashes, restored per-copy configs, separate title saves, and a visible path-checked launcher. Verification recorded an existing isolated title-load log and no active isolated process. A fresh gameplay run remains pending. Setup did not investigate collision or add reverse-engineering results. [Procedure](tools/GAMEPLAY-TEST.md)

- C18 has a 104-vertex, 119-plane lamp hull candidate. Scene pairing is unverified. [Details](blackwater/docs/C18_STANDALONE_COLLISION.md)
- Ghidra confirms C18 `merged_phys` uses PACK v8 and prior targeted trace shows caller `0x000a8198` validates it through `FUN_00199a60`, followed by generic list helpers. The current MCP database has no function/xref at these addresses, so references could not be reconstructed. Inspected candidate `FUN_00462e60`: it enqueues an object on a list and is called by `FUN_00462f20`; no collision or PACK link appears. Hull-specific parsing/registration remains unverified. No broad analysis ran. [Trace](research/ghidra-c18/pack-trace-analysis.log)
- Lamp movement did not establish reproducible contact; no hull modification or custom-platform standing is verified.
- Both normal and isolated game archives and six isolated saves match recorded original hashes. Temporary input profile and active selection were restored. [Status](STATUS.md)

- C18 coordinate mapping check: v0.3.3 capture identifies static section 1510800/OID 2044 (column) at the visible waterfront pedestal and provides mesh-local-to-clip matrices, but no reusable object-to-world transform or link from merged_phys hull coordinates. Collision-to-world mapping remains unresolved; see [analysis](blackwater/docs/C18_MERGED_PHYS_PARSER.md).

- Runtime C18 investigation: existing v0.3.3 RSX capture verifies the pedestal render signature in a draw, but contains no guest address. The bounded `runtime_mesh_probe.py` can check residency only when RPCS3 is running; it cannot trace accesses or identify a consumer. Existing Ghidra PACK validation/shared-list evidence does not prove collision loading. Runtime hull location and consuming function remain unknown. [Evidence and limits](blackwater/docs/C18_STANDALONE_COLLISION.md).

- Runtime hull signature test: isolated install1/install2 hashes matched recorded originals. Built a SHA-256-verified 48-byte signature from C18 merged_phys trash-bag record 52 vertices (file offset 0xb3334); probe found no RPCS3 process after its one launch attempt exited, so no scan, guest address or memory-byte verification resulted. Signature and attempt are in 
eports/c18-hull-signature.json and 
eports/c18-hull-runtime-residency.json (probe report unavailable because attach failed).
- Saved residency report `reports/c18-hull-runtime-residency.json` records matches at `0x4368b7280` and `0x250272b7280`, equally offset (`+0x62b7280`) in committed private RPCS3 regions. The probe scanned 1 GiB of 8.02 GiB readable memory, so coverage is incomplete. Duplication may indicate an alias; no guest-map metadata proves either host address maps to PS3 guest memory. A later read-back attempt found no running process, so bytes were not independently reverified. No access trace or consumer function was recorded. To identify one, use a debugger data-read watchpoint on a mapped guest address and capture the stopped thread PC/backtrace; current residency probe cannot do this. Existing Ghidra PACK/list lead remains unproven for collision loading.

- RPCS3 mapping/watchpoint follow-up: both signature hits differ by `0x20000000000`, with identical offset `0x62b7280`; the saved probe reports both as committed private memory and incomplete scan coverage. Existing tools do not expose RPCS3's guest mapping tables, so these cannot safely be translated into guest addresses. Source fingerprints identify RPCS3 revision `0ca5eb0e` but local emulator source files are absent. Thus read-watchpoint support could not be verified from the available source; no exact debugger procedure is established. A proven mapping plus emulator-provided guest-address read watchpoint and stopped PPU/SPU PC/backtrace is required to name the consumer. Ghidra's C18 PACK/list lead remains generic and unconfirmed.

- RPCS3 `vm.cpp` at pinned revision `0ca5eb0e` defines `g_base_addr` as the emulated VM reservation and `g_sudo_addr = g_base_addr + 0x100000000` as its unprotected mirror; mapping code places guest offset `addr` at both `g_base_addr + addr` and `g_sudo_addr + addr` (source: https://github.com/RPCS3/rpcs3/blob/0ca5eb0e/rpcs3/Emu/Memory/vm.cpp). Thus matching contents alone are insufficient to classify host hits. The two saved addresses are separated by 0x20000000000, not the source-defined 4-GiB mirror delta, and cannot be assumed to be the pair.
- Read-only guest verification: in a debugger attached to the matching RPCS3 build, inspect runtime `vm::g_base_addr`; compute `guest = host_match - g_base_addr` (or `host_match - g_sudo_addr`) and accept only if the result is a valid 32-bit guest offset and falls in the VM's mapped range. Then use `ReadProcessMemory` only at `g_base_addr + guest` for the 48 prepared signature bytes and compare SHA-256 to `f8d456ea19e3fd4bfb04acc3129fd8b35d76ecd18fe854e06c6c7e67fb7232d9`; check the mirror separately. No live base pointer or readback was available here, so no guest address is claimed.
