"""Keep the strict diagnosis identical; avoid unneeded ordinary-net objects."""
from pathlib import Path
import common as c

MODES=('control','selected_rects')
SCRIPT='diagnose_guide_connectivity.py'


def rewrite(text):
    anchors=[
        ('def parse_guides(guide_path: Path) -> dict[str, list[GuideRect]]:',
         'def parse_guides(guide_path: Path, split_only: bool = False) -> dict[str, list[GuideRect]]:'),
        ('    cur_net: str | None = None\n    with guide_path.open',
         '    cur_net: str | None = None\n    keep_net = True\n    with guide_path.open'),
        ('''            if len(parts) == 1:
                cur_net = parts[0]
            elif stripped.endswith("("):
                cur_net = stripped[:-1].strip()''',
         '''            if len(parts) == 1:
                cur_net = parts[0]
                keep_net = not split_only or is_hbt_split_net(cur_net)
            elif stripped.endswith("("):
                cur_net = stripped[:-1].strip()
                keep_net = not split_only or is_hbt_split_net(cur_net)'''),
        ('''                    nets[cur_net].append(
                        GuideRect(
                            layer=layer,
                            x1=int(parts[0]),
                            y1=int(parts[1]),
                            x2=int(parts[2]),
                            y2=int(parts[3]),
                        )
                    )''',
         '''                    # Parse every numeric field, including ordinary nets.
                    # Malformed non-selected rectangles must still fail.
                    x1 = int(parts[0])
                    y1 = int(parts[1])
                    x2 = int(parts[2])
                    y2 = int(parts[3])
                    if keep_net:
                        nets[cur_net].append(GuideRect(layer, x1, y1, x2, y2))'''),
        ('    guides = parse_guides(guide_path)\n',
         '    guides = parse_guides(guide_path, split_only=split_only)\n'),
        ('    upper_guides = parse_guides(upper_path) if upper_path.exists() else {}\n',
         '    upper_guides = parse_guides(upper_path, split_only=split_only) if upper_path.exists() else {}\n')]
    for old,new in anchors:
        c.require(text.count(old)==1,'Unknown frozen diagnosis anchor: '+old[:100])
        text=text.replace(old,new)
    return text


def install(folder):
    """Only a new private directory is written; never installed evaluator files."""
    folder=Path(folder);folder.mkdir()
    text=(c.HERE/'reference_checks'/SCRIPT).read_text('utf-8')
    target=folder/SCRIPT;c.write(target,rewrite(text))
    # Python resolves sibling helpers, all unmodified frozen copies.
    for name in ('mol_hbt_common.py','mol_layer_share_common.py'):
        (folder/name).write_bytes((c.HERE/'reference_checks'/name).read_bytes())
    return target
