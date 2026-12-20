# Complete structural coverage with bounded two-HBT global routing - v13.2

One input-feature policy applies to all designs. Design identifiers locate the
provided input and official design configuration. No case-specific parameter
table, historical route, saved candidate or official timing result is an input.

```bash
bash run.sh CASE/grt_input OUTPUT_DIR PLATFORM_DIR THREADS
```

Allocate at least eight CPU slots. This implementation uses a total of eight.
The entry writes `5_1_grt.odb` with complete routing guides and `route.guide`.
Python helpers use the standard library only. Linux x86-64 executables and
required libraries are bundled with relative runtime library paths.

The checked fast pattern/batch FastRoute kernel, native input partition and
input-feature M2/spatial resource policy are retained. A linked-Liberty and
original-SDC metadata gate protects very large constrained asynchronous-control
roots by retaining the fast router and restoring the original M2 adjustment.
It does not query timing paths or alter constraints.

Optional MLS uses a bounded planning pool of up to four input-derived or
Liberty-qualified registered-data roots. Complete structural endpoint sets
are computed with a per-load-root limit of 65,536 visits and a global limit
of 4,000,000 visits. Unknown/truncated roots are not treated as complete.
The numeric geometry search enforces minimum complete coverage 128 inside
the feasible search. It compares feasible local and wider return envelopes using complete
structural credit. A wider solution is eligible only when its actual
post-completion peak branch fanout is no larger than the local solution.
The compared peak is the maximum of the remaining source loads plus
the outgoing HBT and the moved loads on the return branch. An unknown
or unavailable wider solution retains the local fallback. This is a
structural resource constraint, not a prediction of extracted timing.
Original source-access, spacing, grid, capacity and detour guards remain.

At most one original 2D family receives exactly two passive HBTs and three
physical subnets. Original 3D nets retain their HBTs. Guarded nearby-load
completion keeps the fixed pair and does not gain extra selection credit.
Full original-instance, folded-terminal, non-target-net and native-HBT checks
remain mandatory before complete guide and final ODB validation.

Metadata clock exclusion keeps the original register-clock test. A negative
actual clock-network precheck avoids clock-arrival computation; positive
network decisions and missing-API cases retain the original arrival query.
The same rule is checked during inventory and before construction. The
Liberty-only `is_clock` property is not used as a network substitute.

The native classifier is used for supported representations. Special layer
manifests and unsupported naming retain the original Python classifier.
All constructed subnets still pass the original per-die classification checks.

The full entry includes fresh-input checks, loading, feature analysis,
planning, optional construction, routing, guide merging, ODB publication and
private-workspace cleanup. It does not invoke Git, materialize, compilation,
network access, detailed routing, extraction or the official evaluator.

`src/native` and `src/native_delta.json` bind the public OpenROAD source delta.
`src/native_helpers` contains the numeric planner source; its runtime identity
is bound by `src/native_helper_manifest.json`. Upstream licenses are retained
under `LICENSES`. `algorithm_doc.pdf` describes the actual method.

No benchmark designs, selected-net tables, calibration references or saved
physical/evaluation results are shipped inside the participant program.

## Entry I/O implementation inherited from revision 13.1

The logical policy family remains major version 13 in entry metadata.
Revision 13.2 changes the generic return-envelope admission described
above. The following entry I/O implementations are retained from 13.1.

For a fully verified batch with zero groups and zero added HBTs, the fresh
private original DEF is retained instead of serializing an identical design.
The complete before/after constructor snapshots and connectivity checks still run.
A nonempty batch always emits its constructed canonical DEF.

A participant-authored native scanner handles canonical ASCII guide text.
It still parses all four numeric fields of every ordinary and selected rectangle.
Only the same HBT-subnet records used by the reference diagnosis are materialized.
Unsupported formats, Unicode or integers outside the native fast path use the
complete original Python parser. Geometric predicates, layer checks, failure
sets and ordinary-net checks retain their original definitions.
The scanner source is src/native_helpers/guideparse383.cpp; its wrapper and
source/binary SHA256 binding are src/guideparse383.py and
src/native_guide383_manifest.json. A compiler is not needed at entry time.

Guide loading into the isolated finalizer may overlap the two mandatory
read-only guide checks. The finalizer waits for their successful atomic PASS
gate before clock finalization, final file writes and publication. A failed or
invalid gate prevents final ODB output. CPU allocation remains a total of eight.
Executed timestamp and checker-result proofs are emitted in diagnostics.
No previous guide, physical result, evaluation metric or selected plan is reused
by the participant algorithm.

To rebuild the extra scanner with the matching Linux toolchain, compile:

```bash
g++ -O3 -std=c++17 -shared -fPIC -static-libstdc++ -static-libgcc \
  src/native_helpers/guideparse383.cpp -o src/native_lib/guideparse383.so
```

A rebuilt binary needs a regenerated SHA256 entry in
src/native_guide383_manifest.json. The packaged binary is already bound to its
included source and its calibrated software manifest. GCC runtime license and
exception notices accompany the upstream licenses.
