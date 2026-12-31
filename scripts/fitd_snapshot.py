"""Compare the offline skill with an explicitly supplied local FITD checkout."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'fitd.lock.json'
SOURCE = 'https://github.com/xjq11029/feature-implementation-traceability-diagram'
FILES = ('SKILL.md', 'agents/openai.yaml', 'assets/example.json',
         'assets/shared.json', 'references/notation.md', 'scripts/render.py', 'scripts/gallery.py')


def fingerprint(base):
    folder = base / 'skills' / 'fitd'
    return {name: hashlib.sha256((folder/name).read_text('utf-8').encode('utf-8')).hexdigest()
            for name in FILES}


def verify(upstream=None, record=False):
    local = fingerprint(ROOT)
    if upstream is not None:
        if upstream.resolve() == ROOT or not (upstream/'fitd.py').is_file():
            raise SystemExit('请提供独立 FITD 仓库的根目录')
        other = fingerprint(upstream)
        diff = [name for name in FILES if local[name] != other[name]]
        if diff:
            raise SystemExit('与独立 FITD 不一致：'+', '.join(diff))
        if not record:
            for view in ('overview.svg', 'matrix.svg', 'F-003.svg', 'shared.html'):
                path = Path('assets')/view
                if (ROOT/path).read_text('utf-8') != (upstream/path).read_text('utf-8'):
                    raise SystemExit('示例图不一致：'+str(path))
    manifest = {'source': SOURCE, 'sha256': local}
    if record:
        if upstream is None:
            raise SystemExit('更新清单前须与独立 FITD 仓库比对')
        LOCK.write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8', newline='\n')
    elif json.loads(LOCK.read_text('utf-8')) != manifest:
        raise SystemExit('离线技能与快照清单不一致，请按 FITD.md 核查来源')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('upstream', type=Path)
    parser.add_argument('--record', action='store_true')
    options = parser.parse_args()
    verify(options.upstream, options.record)
    print('FITD 快照清单已更新' if options.record else 'FITD 快照、三幅 SVG 和共享文件图册均与上游一致')
