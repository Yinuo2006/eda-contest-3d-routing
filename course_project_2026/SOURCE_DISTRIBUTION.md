# Source distribution and reproduction

This public directory contains the participant-authored course source, modified FastRoute/OpenROAD source overlay, scripts, licenses and numerical experiment evidence. Existing upstream repository files/history are retained separately at the repository root.

Compiled Linux artifacts are excluded from this Git tree. The 106,450,168-byte OpenROAD executable exceeds GitHub's 100 MiB regular-file limit; source distribution also avoids duplicating the other shared libraries. `omitted_runtime_artifacts.json` records every excluded file's exact size and SHA-256.

For the existing frozen binary runtime, use the full `Code_Materials.zip` from the course delivery directory, or restore its verified files into a checkout:

```bash
python3 tools/restore_runtime.py --archive /path/to/Code_Materials.zip
```

The original archive remains at `course_delivery_20261215/deliverables/Code_Materials.zip` on the development machine. It is not embedded in Git. Alternatively rebuild the matching public OpenROAD source with the supplied participant source overlay and original manifests; see `runtime_v13_2/src/native_delta.json`, `runtime_v13_2/native_manifest.json` and the main README. Native extension compilation additionally requires a matching SDK/toolchain.

Offline numerical analysis and source-package checks require only Python's standard library and do not require restoring compiled artifacts:

```bash
python3 tools/check_package.py
python3 tools/analyze_evidence.py
```

No benchmark inputs, confidential evaluator implementation, SSH keys or account credentials are added by this synchronization. The frozen compatibility defect and the separately checked current-input packaging recipe remain documented; no new routing experiment or hidden-design evaluation is claimed.
