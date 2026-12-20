"""Private mutable files over immutable installed flow/input aliases; no history."""
import os
from pathlib import Path
import shutil
import stat
import time
import common as c
import prepare_flow as stock

MODES = ('control', 'shared_flow', 'shared_buffered')
PRIVATE = {
    'util/generate-vars.sh', 'scripts/global_route.tcl',
    'scripts_3D/diagnose_guide_connectivity.py',
    'scripts_3D/mol_hbt_common.py',
    'scripts_3D/load_cts.tcl', 'scripts_3D/global_route_die_by_die.tcl',
    'scripts_3D/global_route_single_pass.tcl',
    'scripts_3D/finalize_die_by_die_grt.tcl',
}


def link(source, target):
    """Never chmod/open for write through an alias. No copy fallback in timings."""
    source = Path(source).resolve(strict=True)
    c.require(not target.exists() and not target.is_symlink(), 'Alias target exists: '+str(target))
    os.symlink(str(source), str(target), target_is_directory=source.is_dir())


def prepare(e, _chosen=None):
    mode = e.get('ENGINE_V15_BOOTSTRAP_MODE')
    c.require(mode in MODES, 'Invalid V15 bootstrap mode')
    if mode == 'control':
        return stock.prepare(e)
    start = time.monotonic()
    target, work = Path(e['CAL_FLOW_ROOT']).resolve(), Path(e['CAL_RUN_WORK']).resolve()
    c.require(target == work/'flow' and not target.exists(), 'Need new private CAL_RUN_WORK/flow')
    kind, original, overlay = stock.choose_flow(e) if _chosen is None else _chosen
    c.require(kind == 'image' and overlay is None, 'V15 aliases require the pinned image flow')
    platform = Path(e['CAL_PLATFORM']).resolve(strict=True)
    for source in (original, platform):
        c.require(source != target and source not in target.parents and target not in source.parents,
                  'New flow overlaps immutable source')
    config_text = e['CAL_CONFIG_REL']
    rel = Path(config_text)
    c.require(not rel.is_absolute() and '..' not in rel.parts and '\\' not in config_text,
              'Config path escapes flow')
    c.require(len(rel.parts) >= 3 and rel.parts[0] == 'designs', 'Unexpected case config path')
    design_dir = rel.parent.as_posix()
    physical_dirs = {'.', 'scripts', 'scripts_3D', 'util'}
    for p in [rel.parent]+list(rel.parent.parents):
        physical_dirs.add(p.as_posix())
    aliases, copied = [], []
    def clone(src, dst, name='.'):
        if name == design_dir:
            stock.copy_sources(src, dst)
            copied.append(name+'/')
        elif name in physical_dirs:
            dst.mkdir()
            for p in sorted(src.iterdir()):
                if p.name in stock.IGNORE or p.name in ('vars.tcl', 'vars.gdb'):
                    continue
                child = p.name if name == '.' else name+'/'+p.name
                clone(p, dst/p.name, child)
        elif name in PRIVATE:
            c.require(src.is_file(), 'Private flow file missing: '+name)
            shutil.copyfile(src, dst)
            dst.chmod(src.stat().st_mode | stat.S_IWUSR)
            copied.append(name)
        else:
            actual = src.resolve(strict=True)
            c.require(actual == original or original in actual.parents,
                      'Installed alias escapes original flow: '+str(src))
            link(actual, dst)
            aliases.append(dict(destination=name, source=str(actual), directory=actual.is_dir()))
    clone(original, target)
    clone_seconds = time.monotonic()-start
    cfg = target/rel
    c.require(not cfg.parent.is_symlink() and cfg.parent.resolve() == cfg.parent,
              'Supplied design must be written only to private directory')
    collateral = Path(e['CAL_INPUT']).parent/'flow_design'
    if collateral.is_dir():
        shutil.copytree(collateral, cfg.parent, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('.git','__pycache__'))
    c.require(cfg.is_file(), 'Missing supplied/image config: '+str(rel))
    (target/'platforms').mkdir()
    pdk = target/'platforms/nangate45_3D'
    link(platform, pdk)
    aliases.append(dict(destination='platforms/nangate45_3D',source=str(platform),directory=True))
    for n in ('config.mk','fastroute.tcl','setRC.tcl'):
        c.require((pdk/n).is_file(), 'Explicit platform missing '+n)
    for n in stock.REQUIRED:
        c.require((target/n).is_file(), 'Prepared flow missing '+n)
    for n in PRIVATE:
        c.require((target/n).is_file() and not (target/n).is_symlink(), 'Mutable flow file aliases source: '+n)
    wrapper = target/'scripts/global_route_die_by_die.tcl'
    c.require('global_route_die_by_die.tcl' in wrapper.read_text('utf-8'), 'Unknown public wrapper')
    shutil.copyfile(wrapper, target/'scripts/global_route.tcl')
    record = dict(schema_version=3, bootstrap_mode=mode,selected_flow_source=kind,
        original_flow=str(original), public_overlay=None,isolated_flow=str(target),case_config=str(cfg),
        supplied_platform=str(platform),git_required=False,materialize_called=False,build_called=False,
        real_public_openroad=e['CAL_REAL_OPENROAD'],
        core_sha256={n:stock.file_hash(target/n) for n in stock.REQUIRED},
        stage_wrapper_sha256=stock.file_hash(target/'scripts/global_route.tcl'),
        version_files_are_read_only_context=True,aliases=aliases,private_copies=copied,
        immutable_aliases_never_opened_for_write=True,clone_seconds=clone_seconds,
        total_prepare_seconds=time.monotonic()-start)
    c.dump(Path(e['CAL_DIAG'])/'bootstrap.json',record)
    print('ENGINE_V15_BOOTSTRAP mode=%s aliases=%d private=%d'%(mode,len(aliases),len(copied)),flush=True)
    return record


def buffered(text):
    """Same Bash generator; three output descriptors instead of repeated open()."""
    header="echo 'export FLOW_HOME=${FLOW_HOME:-$(pwd)}' > $1.sh"
    c.require(text.count(header)==1, 'Unknown generator header')
    guard='''# Fresh outputs only: original .tcl/.gdb generator appends.
for ext in sh tcl gdb; do
  [[ ! -e "$1.$ext" && ! -L "$1.$ext" ]] || { echo 'V15 output already exists' >&2; exit 2; }
done
exec 3>"$1.sh"
v15_outputs_open=0
echo 'export FLOW_HOME=${FLOW_HOME:-$(pwd)}' >&3'''
    text=text.replace(header,guard)
    anchor='    # handle special case where the variable needs to be splitted in Tcl code\n'
    c.require(text.count(anchor)==1,'Unknown generator first-output site')
    text=text.replace(anchor,'''    if [[ "$v15_outputs_open" == 0 ]]; then
        exec 4>"$1.tcl" 5>"$1.gdb"
        v15_outputs_open=1
    fi
'''+anchor)
    for ext,fd,count in (('sh',3,2),('tcl',4,3),('gdb',5,3)):
        old='>> $1.'+ext
        c.require(text.count(old)==count,'Unknown generator output sites: '+ext)
        text=text.replace(old,'>&'+str(fd))
    c.require('>> $1.' not in text,'Unconverted generator output')
    return text


def proof(folder, mode):
    root=Path(folder);diag=root/'diagnostics';flow=root/'work/flow'
    b=c.read(diag/'bootstrap.json');v=c.read(diag/'vars_patch.json')
    c.require(mode in MODES and v.get('bootstrap_mode')==mode,'Actual V15 generator mode differs')
    c.require(v.get('buffered_outputs')==(mode=='shared_buffered'),'Actual generator buffering differs')
    if mode=='control':
        c.require(b['schema_version']==2,'Control did not use stock bootstrap')
    else:
        c.require(b.get('bootstrap_mode')==mode and b.get('aliases'),'Alias bootstrap missing')
        for item in b['aliases']:
            p=flow/item['destination']
            c.require(p.is_symlink() and p.resolve(strict=True)==Path(item['source']),
                      'Immutable alias differs: '+str(p))
        for name in PRIVATE:
            c.require((flow/name).is_file() and not (flow/name).is_symlink(),'Mutable file is aliased: '+name)
        c.require(not Path(b['case_config']).is_symlink(),'Case config is aliased')
    return dict(mode=mode,stock_bootstrap=mode=='control',immutable_aliases_verified=True,
        mutable_files_private=True,buffered_outputs=mode=='shared_buffered',
        alias_count=len(b.get('aliases',[])),fresh_configuration=True)
