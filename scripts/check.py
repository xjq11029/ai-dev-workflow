"""Offline checks for published diagrams and the portable skill. Not product tests."""
import copy
import json
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from fitd_snapshot import verify

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT/'skills/fitd'
ASSETS = ROOT/'assets'


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def render(where, data, expected=0, *options):
    source = where.with_suffix('.json')
    source.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    result = subprocess.run([sys.executable, '-B', str(SKILL/'scripts/render.py'), str(source), str(where), *options],
                            capture_output=True, encoding='utf-8', errors='replace')
    require(result.returncode == expected, result.stderr or '错误的退出状态')


def text(path):
    return path.read_text(encoding='utf-8')


verify()
with tempfile.TemporaryDirectory() as td:
    work = Path(td)
    data = json.loads(text(SKILL/'assets/example.json'))
    render(work/'sample', data)
    require({f.stem for f in (work/'sample').glob('*.svg')} == {'overview','matrix','F-003'}, '必交图不齐')
    for svg in (work/'sample').glob('*.svg'):
        require(text(svg) == text(ASSETS/svg.name), '请重建 '+svg.name)
    before = (work/'sample/overview.svg').read_bytes()
    render(work/'sample', data, 2)
    require((work/'sample/overview.svg').read_bytes() == before, '不应覆盖同名图')
    overview = ET.fromstring(before)
    labels = ' '.join(overview.itertext())
    f = data['features']['F-003']
    for s in f['steps']:
        require(s.get('endpoint', s['ref'].split('.')[-1]+'()') in labels, '缺少 '+s['ref'])
    require(all(k in labels for k in f['checks']) and 'tasks.completed' in labels, '数据或验收缺失')
    require(any(n.get('stroke-dasharray') for n in overview), '缺少验收关联')
    require('写 tasks.completed' in labels and '读 session.ownerId' in labels, '缺少函数读写边界')
    writers = [s['ref'] for s in f['steps'] if any(a['op']=='write' and a['resource']=='tasks.completed'
                                                    for a in s['access'])]
    require(writers == ['repo.updateOwned'], '持久化写入者与案例不一致')
    shared = json.loads(text(SKILL/'assets/shared.json'))
    render(work/'shared', shared, 0, '--strict', '--html')
    require(text(work/'shared/index.html') == text(ASSETS/'shared.html'), '请重建共享文件图册')
    graph = ET.parse(work/'shared/overview.svg')
    boxes = [n.get('data-module') for n in graph.iter() if n.get('data-module')]
    require(len(boxes) == len(set(boxes)) == len(shared['modules']), '跨功能重复绘制文件')
    edges = {(n.get('data-from'), n.get('data-to')) for n in graph.iter() if n.get('data-edge')}
    require({('page.save', 'page.showState'), ('page.save', 'badge.showCount')} <= edges and
            ('page.showState', 'badge.showCount') not in edges, '并行回显不应绘成串行调用')
    broken = copy.deepcopy(shared)
    broken['modules']['alias'] = broken['modules']['route']
    render(work/'duplicate', broken, 2)
    require(not (work/'duplicate').exists(), '路径冲突不应写出成图')
    bad = copy.deepcopy(data)
    bad['features']['F-003']['test_files']['tests/extra.ts'] = ['T-missing']
    render(work/'bad',bad,2)
    local = {'title':'本地说明','basis':'示例','mode':'design','modules':{'help':{'path':'Help.vue','role':'显隐'}},
             'features':{'F-01':{'goal':'展开','scope':'target','steps':[{'via':'入口','ref':'help.toggle','action':'待定',
             'sig':'toggle() → void','duty':'显示 A & B'}], 'reads':'ui.open','writes':'ui.open','forbidden':'不持久化',
             'result':'说明可见','failures':'重载后收起','checks':{'T-01':'展开','T-02':'重载不保留'}}}}
    render(work/'local',local)
    simple = text(work/'local/overview.svg')
    ET.fromstring(simple)
    require('HTTP' not in simple and 'Express' not in simple and 'toggle()' in simple, '不得给本地功能添加远端调用')
    local['mode'] = 'actual'
    render(work/'unknown',local,2)
    local['features']['F-01']['steps'][0]['evidence'] = 'Help.vue:10'
    render(work/'known',local)

for name in ('overview','matrix','F-003','workflow','design','sequence'):
    root = ET.parse(ASSETS/(name+'.svg')).getroot()
    png = (ASSETS/(name+'.png')).read_bytes()
    require(png.startswith(b'\x89PNG\r\n\x1a\n') and struct.unpack('>II',png[16:24]) ==
            tuple(int(root.get(key))*2 for key in ('width','height')), '检查 PNG 倍率：'+name)
for folder in [ROOT, SKILL, SKILL/'references', ROOT/'tools/audit']:
    for path in folder.glob('*.md'):
        doc = text(path)
        for link in re.findall(r'\]\(([^)\n]+)\)',doc):
            if not link.startswith('#') and '://' not in link:
                require((path.parent/link.split('#')[0]).is_file(), path.name+' 中的链接失效：'+link)
        if path.parent == ROOT and path.name in ('README.md','WORKFLOW.md','EXAMPLE.md'):
            for n in ('overview','matrix','F-003'):
                require(re.search(r'!\[[^\]]+\]\(assets/'+n+r'\.png\)',doc), path.name+' 未嵌入 '+n)
print('PASS: FITD snapshot, shared graph and gallery, three required views, six 2x PNGs, links, evidence, local-only input and overwrite guard')
