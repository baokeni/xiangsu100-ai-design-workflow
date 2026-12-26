"""Compare the files actually loaded by the course to its release manifest."""
import argparse
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('manifest', type=Path)
parser.add_argument('skills_dir', type=Path)
args = parser.parse_args()
manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
failed = []
for module in manifest['modules']:
    for entry in module['files']:
        path = args.skills_dir / Path(entry['path']).relative_to('skills')
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
            failed.append(str(path))
for entry in manifest.get('package_files', []):
    path = args.manifest.parent / entry['path']
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
        failed.append(str(path))
if failed:
    print('文件缺失或与随包版本不同：\n' + '\n'.join(failed))
    raise SystemExit(2)
print(f"已验证 {manifest['package_version']} · {args.skills_dir.resolve()} · {len(manifest['modules'])} 个模块")
