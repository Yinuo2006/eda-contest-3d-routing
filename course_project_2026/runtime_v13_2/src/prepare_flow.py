#!/usr/bin/env python3
"""Prepare an isolated public GRT flow from installed files; no Git/build calls."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys

REQUIRED = (
    'Makefile', 'util/generate-vars.sh', 'scripts/load.tcl',
    'scripts/read_liberty.tcl', 'scripts_3D/load_cts.tcl',
    'scripts/global_route_die_by_die.tcl', 'scripts_3D/global_route_die_by_die.tcl',
    'scripts_3D/global_route_single_pass.tcl', 'scripts_3D/finalize_die_by_die_grt.tcl',
    'scripts_3D/export_die_net_lists.py', 'scripts_3D/die_net_common.py',
)
IGNORE = ('.git', '__pycache__', 'results', 'logs', 'reports', 'objects',
          'vars.sh', 'platforms')


def file_hash(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1024*1024), b''):
            h.update(b)
    return h.hexdigest()


def copy_sources(source, target):
    # Only this newly allocated target is written; existing trees remain read-only.
    shutil.copytree(source, target, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(*IGNORE))
    # Installed flow can be mounted/read as 0555/0444; only the clone becomes writable.
    for p in [target]+list(target.rglob('*')):
        p.chmod(p.stat().st_mode | stat.S_IWUSR | (stat.S_IXUSR if p.is_dir() else 0))


def choose_flow(e):
    mode = e.get('BASELINE_FLOW_SOURCE', 'auto')
    if mode not in ('auto', 'source-tree', 'materialized', 'image'):
        raise ValueError('Unknown BASELINE_FLOW_SOURCE: '+mode)
    base = Path(e['BASELINE_ROOT'])
    source = base/'OpenROAD-3D/flow'
    overlays = [base/'OpenROAD-GRT-HBT/flow_scripts', base/'OpenROAD-GRT/flow_scripts']
    # HBT spelling has priority, matching the installed public helper; never mix both.
    overlay = next((p for p in overlays if p.is_dir()), None)
    candidates = [('image', Path(e.get('EVALUATOR_FIXED_OPEN3D_ROOT',
                                    '/opt/contest/evaluator-flow/OpenROAD-3D'))/'flow', None),
                  ('materialized', Path(e['MATERIALIZED_OPEN3D'])/'flow', None),
                  ('source-tree', source, overlay)]
    for kind, flow, extra in candidates:
        if mode not in ('auto', kind):
            continue
        if kind == 'source-tree' and extra is None:
            continue
        if not (flow/'Makefile').is_file():
            print('BASELINE_FLOW_PROBE: '+kind+' missing '+str(flow/'Makefile'),flush=True)
            continue
        # Validate the combined installed tree before copying: no stock-router fallback.
        missing = [n for n in REQUIRED if not (flow/n).is_file()
                   and not (extra is not None and (extra/n).is_file())]
        if missing:
            print('BASELINE_FLOW_PROBE: '+kind+' missing '+', '.join(missing),flush=True)
        if not missing:
            return kind, flow.resolve(), extra.resolve() if extra else None
    raise RuntimeError('No complete public die-by-die GRT flow for mode '+mode+
                       '. Need Makefile, scripts_3D and public GRT support. '+
                       'No compilation, network download or stock-router fallback was attempted.')


def prepare(e):
    target = Path(e['CAL_FLOW_ROOT']).resolve()
    work = Path(e['CAL_RUN_WORK']).resolve()
    if target != work/'flow' or target.exists():
        raise ValueError('Flow destination must be a new CAL_RUN_WORK/flow directory')
    kind, original, overlay = choose_flow(e)
    if target == original or original in target.parents or target in original.parents:
        raise ValueError('New flow must not overlap installed flow')
    config_text = e['CAL_CONFIG_REL']
    config_rel = Path(config_text)
    if config_rel.is_absolute() or '..' in config_rel.parts or '\\' in config_text:
        raise ValueError('Case map path must stay within the isolated flow')
    copy_sources(original, target)
    if overlay:
        copy_sources(overlay, target)
    cfg = (target/config_rel).resolve()
    if target not in cfg.parents:
        raise ValueError('Case configuration escapes isolated flow')
    collateral = Path(e['CAL_INPUT']).parent/'flow_design'
    if collateral.is_dir():
        shutil.copytree(collateral, cfg.parent, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('.git', '__pycache__'))
    if not cfg.is_file():
        raise RuntimeError('Installed case map/supplied flow_design does not provide '+str(config_rel))
    pdk = target/'platforms/nangate45_3D'
    shutil.copytree(Path(e['CAL_PLATFORM']), pdk)
    for n in ('config.mk', 'fastroute.tcl', 'setRC.tcl'):
        if not (pdk/n).is_file():
            raise RuntimeError('Explicit platform is missing '+n)
    for n in REQUIRED:
        if not (target/n).is_file():
            raise RuntimeError('Missing prepared public flow file: '+n)
    wrapper = target/'scripts/global_route_die_by_die.tcl'
    if 'global_route_die_by_die.tcl' not in wrapper.read_text(encoding='utf-8'):
        raise RuntimeError('Public GRT wrapper does not select the die-by-die implementation')
    shutil.copyfile(wrapper, target/'scripts/global_route.tcl')
    # Unix executable bits from the installed source are retained by copy2/copytree.
    record = dict(schema_version=2, flow_source_request=e.get('BASELINE_FLOW_SOURCE','auto'),
                  selected_flow_source=kind, original_flow=str(original),
                  public_overlay=str(overlay) if overlay else None,
                  isolated_flow=str(target), case_config=str(cfg),
                  supplied_platform=str(Path(e['CAL_PLATFORM']).resolve()),
                  git_required=False, materialize_called=False, build_called=False,
                  real_public_openroad=e['CAL_REAL_OPENROAD'],
                  core_sha256={n:file_hash(target/n) for n in REQUIRED},
                  stage_wrapper_sha256=file_hash(target/'scripts/global_route.tcl'),
                  version_files_are_read_only_context=True)
    with (Path(e['CAL_DIAG'])/'bootstrap.json').open('x', encoding='utf-8') as f:
        json.dump(record, f, ensure_ascii=False, indent=2)
        f.write('\n')
    print('BASELINE_BOOTSTRAP: source={} git_required=0 materialize=0 build=0'.format(kind),flush=True)
    print('BASELINE_FLOW: '+str(target),flush=True)
    return record


if __name__ == '__main__':
    try:
        prepare(os.environ)
    except (OSError, ValueError, RuntimeError) as ex:
        sys.exit('Baseline bootstrap stopped: '+str(ex))
