# FastRoute-based 3D global routing course project

VLSI CAD Fall 2026. 王一诺 2400012827 and 杨睿浩 2400012885.
Repository: https://github.com/Yinuo2006/eda-contest-3d-routing (public).

## Versions and contributions

`runtime_v13_2/` preserves the competition runtime's scripts, modified native sources, original licenses and identity manifests. This Git distribution omits compiled Linux executables/shared libraries; their exact hashes are recorded in `omitted_runtime_artifacts.json`. The complete local `Code_Materials.zip` retains them. The frozen version contains the original directory-name/config-map compatibility defect and is retained for historical reproduction.

Own changes comprise bounded pattern search in the FastRoute kernel, deterministic batch commit, resource-aware M2 capacity adjustments, structurally selected two-HBT MLS, and entry/I/O optimizations. OpenDB, OpenROAD/FastRoute, TritonRoute, OpenSTA and the original die-by-die flow are upstream tools. M2 resource awareness draws on H3D ideas; this is not a reproduction of the complete H3D router.

`extensions/native_bulk/` replaces repeated per-net Tcl layer-range and queue operations with one C++ API call. Across five public cases, 28 complete entries reproduced the full calibrated ODB and guides byte for byte.

`extensions/native_inline/` is an independent research prototype that reuses the loaded DB for final guide import. It restores pre-routing block limits and net signal types. Its ODB bytes differ. Only BPBE has new formal DRT32 quality validation; do not combine its savings with bulk API savings without a new combined experiment.

## Run the frozen baseline

Restore the omitted runtime artifacts from the complete course archive first (see `SOURCE_DISTRIBUTION.md`). Use the official Open3DBench contest image calibrated to the 2026-10-26 release. The public flow must exist at `/opt/contest/evaluator-flow/OpenROAD-3D` and `/opt/contest/lib/common.sh`. The runtime itself does not compile or download anything.

```bash
chmod +x runtime_v13_2/run.sh runtime_v13_2/bin/openroad runtime_v13_2/bin/openroad.real
bash runtime_v13_2/run.sh INPUT/cases/bp_fe/grt_input OUT INPUT/platforms/nangate45_3D 8
```

OUT must be new or empty. Each input has 4_1_cts.def and 4_cts.sdc, with sibling flow_design/config.mk. Benchmarks, the evaluator and confidential evaluation code are intentionally not distributed. Obtain them through the official contest/course channel. Do not run the Linux executable directly on Windows.

## Build the course extension

Use the matching public OpenROAD SDK source and Linux toolchain. The host binary must export the matching C++/Tcl symbols. The archive includes source, not a newly validated portable extension binary.

```bash
export OPENROAD_SRC=/path/to/matching/public/OpenROAD/source
bash tools/build_extensions.sh
python3 tools/make_course_entry.py --base runtime_v13_2 --native native --output build/course_bulk
bash build/course_bulk/run.sh INPUT/cases/ANY_NAME/grt_input OUT INPUT/platforms/nangate45_3D 8
```

This packaging recipe uses a relative module path and current supplied flow_design/config.mk, removing the public-name map. The core changes and two renamed-input tests passed on the server; the newly packaged relative-path loader has only static/unit validation because no new EDA experiments were requested during material preparation. For the exact archived measurement conditions, consult evidence/ and the supplied patch sources.

## Reproduce the reported numbers without EDA

```bash
python3 tools/analyze_evidence.py
python3 tools/check_package.py
```

The scripts recalculate public means, the 9.50 final score, paired runtime savings and the BPBE formal quality delta. All local times include complete entry, publication and cleanup, and exclude detailed routing. They are not new website scores. Failed hidden cases receive -30% on every metric; they are not measured physical regressions. The final hidden failure logs were unavailable, so the local name-map reproduction does not conclusively identify the official failure stage.

## Rebuilding the modified router

The exact binary/source identities are in runtime_v13_2/native_manifest.json and src/native_delta.json. Start from the specified public commit/image, apply the source overlay under src/native/ in a new checkout, and follow the upstream CMake build. Preserve source identifiers and third-party licenses. Never overlay onto the private evaluator or alter grading constraints.

## Material preparation

No new routing, STA, evaluator or server experiments were launched for this course-material archive. The Nov-20 measurements are archived results. Team-specific division of work is deliberately omitted at the authors' request. This directory is the source distribution synchronized from the prepared course materials. See `SOURCE_DISTRIBUTION.md` for the distinction between archived binaries and source files.
