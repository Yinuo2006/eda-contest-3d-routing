from pathlib import Path
import ast,hashlib,json
h=Path(__file__).resolve().parents[1]
m=json.loads((h/'package_manifest.json').read_text(encoding='utf8'))
for name,digest in m['files'].items():assert hashlib.sha256((h/name).read_bytes()).hexdigest()==digest,name
for p in h.rglob('*.py'):ast.parse(p.read_text('utf-8-sig'))
assert not list(h.rglob('*.def')) and not list(h.rglob('*.odb')) and not list(h.rglob('*.spef'))
assert not list(h.rglob('id_ed25519*'))
print('Manifest, Python syntax and design/credential exclusion checks passed')
