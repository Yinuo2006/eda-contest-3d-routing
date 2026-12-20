from pathlib import Path
from zipfile import ZipFile
import argparse,hashlib,json
p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,required=True);o=p.parse_args()
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'omitted_runtime_artifacts.json').read_text(encoding='utf8'))
with ZipFile(o.archive) as z:
    for row in manifest['files']:
        path=(root/row['path']).resolve();assert path.is_relative_to(root.resolve())
        data=z.read('course_project_2026/'+row['path'])
        assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'],row['path']
        if path.exists():assert path.read_bytes()==data,'Refusing to overwrite a different file: '+row['path']
        else:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
        path.chmod(0o755)
print('Restored',len(manifest['files']),'verified runtime artifacts; no EDA run performed')
