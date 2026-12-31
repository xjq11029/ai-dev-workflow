"""从 FITD 输入生成分层追踪总图、模块矩阵与每个目标功能的明细 SVG。"""
import argparse
import json
import re
import unicodedata
from collections import defaultdict
from html import escape
from pathlib import Path, PurePosixPath

INK, GREY, RULE = '#102b42', '#465f72', '#d5e1e7'
TEAL, BLUE, RUST = '#006859', '#244f96', '#9a4617'
MINT, PALE, WHITE = '#e0f5ed', '#f2f6fa', '#ffffff'
FONT = 'Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, '重复键：' + k)
        out[k] = v
    return out


def fields(obj, keys):
    require(isinstance(obj, dict), '期望对象，字段：'+keys)
    for k in keys.split():
        require(k in obj, '缺少字段：' + k)
        s = obj[k]
        require(isinstance(s, str) and s.strip() and s.isprintable(), '需要单行文本：' + k)


def validate_access(step):
    if 'access' not in step:
        return  # Earlier descriptions remain readable, but not fully attributed.
    require(isinstance(step['access'], list), 'access 应为数组：'+step['ref'])
    for item in step['access']:
        fields(item, 'op resource when')
        require(item['op'] in ('read', 'write'), 'access.op 应为 read 或 write')
        require(item['resource'].strip() == item['resource'], '资源名不能带首尾空白')


def access_labels(step, *, short=False):
    if 'access' not in step:
        return ['数据访问：待核实']
    entries = []
    for item in step['access']:
        label = ('读 ' if item['op']=='read' else '写 ') + item['resource']
        entries.append(label if short else label+'  ·  '+item['when'])
    return entries if short or entries else ['无直接数据访问']


def identity(step):
    # 只拆第一个点。HTTP 绑定按方法和路径辨认，不把不同请求合并成 router.handle。
    mid, symbol = step['ref'].split('.', 1)
    return mid + '.' + step.get('endpoint', symbol)


def visits(data, ids):
    """文件 → 函数或绑定 → 功能 → 每次经过的序号与原步骤。"""
    files = {}
    for fid in ids:
        for n, step in enumerate(data['features'][fid]['steps'], 1):
            ref = identity(step)
            rows = files.setdefault(ref.partition('.')[0], {})
            rows.setdefault(ref, {}).setdefault(fid, []).append((n, step))
    return files


def relations(fid, feature):
    """旧输入声明的是一条线性路径。有 edges 时，不再按位置补线。"""
    steps = feature['steps']
    refs = [identity(s) for s in steps]
    if 'edges' not in feature:
        return [(i, i+1, steps[i]['via']) for i in range(1, len(steps)) if refs[i-1] != refs[i]]
    edges = feature['edges']
    require(isinstance(edges, list), fid+' 的 edges 应为数组')
    connected, pairs = defaultdict(set), set()
    for edge in edges:
        require(isinstance(edge, list) and len(edge) == 3, fid+' 关系应为 [起点序号, 终点序号, 关系]')
        i, j, label = edge
        require(all(type(n) is int and 1 <= n <= len(steps) for n in (i, j)), fid+' 关系步骤越界')
        require(isinstance(label, str) and label.isprintable() and label.strip() and len(label) <= 6,
                fid+' 关系应为 1–6 个可见字符')
        a, b = refs[i-1], refs[j-1]
        require(a != b, f'{fid} 同一符号的多次进入不应绘为自调用：{a}')
        require((i, j) not in pairs, f'{fid} 重复关系：{i} → {j}')
        pairs.add((i, j))
        connected[a].add(b)
        connected[b].add(a)
    # 返回、订阅等方向不能倒置，但检查遗漏时只要求在同一连通分量内。
    seen, pending = set(), [refs[0]]
    while pending:
        ref = pending.pop()
        if ref not in seen:
            seen.add(ref)
            pending.extend(connected[ref] - seen)
    require(seen == set(refs), f'{fid} 关系未覆盖：{", ".join(sorted(set(refs)-seen))}')
    return edges


def validate(data, *, strict=False):
    require(isinstance(data, dict), '根节点应为对象')
    for key in ('modules', 'features'):
        require(isinstance(data.get(key), dict) and data[key], key+' 应为非空对象')
    fields(data, 'title mode basis')
    require(data['mode'] in ('design', 'actual'), 'mode 应为 design 或 actual')
    paths = {}
    for name, m in data['modules'].items():
        require(name.strip() and name.strip() == name and name.isprintable() and '.' not in name, '模块 ID 应为不含点的单行文本')
        fields(m, 'path role')
        if 'layer' in m:
            fields(m, 'layer')
            require(len(m['layer']) <= 15 and len(m['layer'].split()) <= 2, '请用简短的分层名称')
        require(not re.search(r'(^/|\\|:|(^|/)\.\.(/|$))', m['path']), '请用项目相对路径')
        path = m['path']
        require(path.strip() == path and path != '.' and str(PurePosixPath(path)) == path,
                '请使用规范的仓库相对路径：'+path)
        owner = paths.setdefault(path, name)
        require(owner == name, f'同一文件不能分配多个模块 ID：{path}（{owner} / {name}）')
    targets = []
    for fid, f in data['features'].items():
        require(re.fullmatch(r'F-[0-9]{1,10}', fid), '无效功能编号：' + fid)
        fields(f, 'goal scope')
        require(f['scope'] in ('target', 'context'), 'scope 应为 target 或 context')
        main = f['scope'] == 'target'
        if main:
            targets.append(fid)
            if strict or 'requirement' in f:
                fields(f, 'requirement')
            require(isinstance(f.get('test_files', {}), dict), 'test_files 应为测试文件与验收编号的映射')
            for path, ids in f.get('test_files', {}).items():
                require(path.strip() and path.isprintable() and not re.search(r'(^/|\\|:|(^|/)\.\.(/|$))', path), '请用相对测试路径')
                require(isinstance(ids, list) and ids and all(t in f['checks'] for t in ids), '测试文件引用了未知验收编号')
            fields(f, 'reads writes forbidden result failures')
            require(isinstance(f['checks'], dict) and len(f['checks']) >= 2, '请至少列出一项正向和一项反向验收')
            for key in f['checks']:
                require(re.fullmatch(r'T-[A-Za-z0-9-]{1,12}', key), '无效验收编号')
                fields(f['checks'], key)
        require(isinstance(f['steps'], list) and f['steps'], '缺少调用步骤：' + fid)
        for i, s in enumerate(f['steps']):
            fields(s, 'ref')
            module, _, symbol = s['ref'].partition('.')
            require(module in data['modules'] and symbol.strip() and symbol == symbol.strip(), '未知模块或符号：' + s['ref'])
            validate_access(s)
            if 'endpoint' in s:
                fields(s, 'endpoint')
                require(s['endpoint'] == s['endpoint'].strip(), 'endpoint 不能带首尾空白')
            if main:
                fields(s, 'via sig duty action')
                if strict:
                    require('access' in s, f'{fid} 第 {i+1} 步缺少 access；无直接访问请写 []')
                require(len(s['via']) <= 6, '请用简短关系名，在 duty 中说明细节')
                require((s['via'] == '入口') == (i == 0), '只有首步标为入口')
                if s['via'] == 'HTTP':
                    require(s.get('endpoint') == s['sig'], 'HTTP 绑定与请求签名必须一致')
                require(s['action'] in ('新增', '修改', '复用', '待定'), '无效动作：' + s['action'])
                if data['mode'] == 'actual' or 'evidence' in s:
                    fields(s, 'evidence')
        if 'edges' in f:
            require(main, '背景不渲染调用边，请只为本次功能填写 edges：'+fid)
            relations(fid, f)
        if main and strict:
            operations = {a['op'] for step in f['steps'] for a in step['access']}
            for op in ('read', 'write'):
                summary = f[op+'s'].strip()
                require((summary != '无') == (op in operations),
                        f'{fid} 的 {op}s 与逐步 access 不一致；无此类访问时摘要写「无」')
    require(targets, '至少指定一个本次功能 target')
    return targets


PURPLE = '#644293'
PALETTE = (BLUE, TEAL, RUST, PURPLE, '#9a305a', '#196879')


def units(text):
    return sum(1.04 if unicodedata.east_asian_width(c) in 'WF' else .67 for c in text)


def wrap(text, width, size):
    """优先在标识符或短路径两侧断行；长标识符仍受卡片宽度限制。"""
    line = ''
    for word in re.findall(r'(?:[A-Za-z0-9_./():?@-]+|.)[。！？，；、]*', text):
        if line and units(line+word)*size > width:
            yield line.rstrip()
            line = ''
        if units(word)*size > width:
            for ch in word:
                if line and units(line+ch)*size > width:
                    yield line
                    line = ''
                line += ch
        else:
            line += word if line else word.lstrip()
    if line:
        yield line


class Diagram:
    def __init__(self, width, title, data, note):
        self.w = width
        kind = '设计' if data['mode'] == 'design' else '实装'
        self.tags = [f'<title>{escape(title)}</title>']
        self.rect(0, 0, width, 7, TEAL)
        y = self.lines(28, 42, f"FITD    /    {kind}    ·    {data['basis']}", width-56, 17, TEAL, True)
        y = self.lines(28, y+16, title, width-56, 29, INK, True)
        self.y = self.lines(28, y, note, width-56, 16, GREY) + 9

    def group(self, ids, **attrs):
        fields = {'features': ' '.join(ids), **attrs}
        self.tags.append('<g ' + ' '.join(f'data-{k}="{escape(v)}"' for k, v in fields.items()) + '>')

    def end(self):
        self.tags.append('</g>')

    def rect(self, x, y, w, h, fill, r=0, stroke='none'):
        self.tags.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}"/>')

    def label(self, x, y, text, size, color=INK, bold=False, anchor='start'):
        self.tags.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                         f'font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(text)}</text>')

    def lines(self, x, y, text, width, size, color=INK, bold=False):
        for line in wrap(text, width, size):
            self.label(x, y, line, size, color, bold)
            y += size+7
        return y

    def finish(self, height):
        return '\n'.join([f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{height}" '
                          f'viewBox="0 0 {self.w} {height}" role="img" font-family="{FONT}">',
                          '<rect width="100%" height="100%" fill="white"/>', *self.tags, '</svg>', ''])


def members(rows):
    return list(dict.fromkeys(fid for hits in rows.values() for fid in hits))


def matrix(data):
    features = data['features']
    files = visits(data, features)
    label, cell = 432, 236
    w = label + len(features)*cell + 56
    p = Diagram(w, '文件 × 功能   /   '+data['title'], data,
                '横向反查共用符号，纵向按编号还原每一次进入。横线表示未参与；背景不授权修改。')
    y = p.y
    h = 54 + max(25*len(list(wrap(f['goal'], cell-30, 18))) for f in features.values())
    p.rect(28, y, w-56, h, INK, 8)
    p.label(44, y+34, '文件编号   /   函数或路由绑定', 19, WHITE, True)
    for i, (fid, f) in enumerate(features.items()):
        x = 28+label+i*cell
        target = f['scope'] == 'target'
        p.rect(x, y, cell, h, TEAL if target else '#36526b', 0, WHITE)
        p.label(x+14, y+28, fid+('   本次' if target else '   背景'), 16, WHITE, True)
        p.lines(x+14, y+56, f['goal'], cell-30, 18, WHITE, True)
    y += h
    for mid, module in data['modules'].items():
        rows = files.get(mid, {})
        p.group(members(rows), module=mid)
        head = f'{mid}   /   {module["path"]}     ·     {module["role"]}'
        height = 18 + 24*len(list(wrap(head, w-92, 17)))
        p.rect(28, y, w-56, height, '#e6effa')
        p.lines(44, y+26, head, w-92, 17, BLUE, True)
        y += height
        for ref, hits in rows.items():
            p.group(hits, ref=ref)
            cols = [' · '.join(f'{n:02}' for n, _ in hits.get(fid, [])) or '—' for fid in features]
            symbol = ref.split('.', 1)[1]
            height = 16 + 24*max(len(list(wrap(symbol, label-32, 17))),
                                 *(len(list(wrap(value, cell-30, 17))) for value in cols))
            p.lines(44, y+26, symbol, label-32, 17, INK, True)
            for i, (fid, value) in enumerate(zip(features, cols)):
                x = 28+label+i*cell
                active = features[fid]['scope'] == 'target'
                if active:
                    p.rect(x, y, cell, height, '#f0faf7')
                p.rect(x, y, 1, height, RULE)
                p.lines(x+14, y+26, value, cell-30, 17, TEAL if active else GREY, fid in hits)
            y += height
            p.rect(28, y-1, w-56, 1, RULE)
            p.end()
        p.end()
    return p.finish(y+28)


def node_lines(ref, hits, width, colors, detail):
    """同一行内保留每次经过的动作、直接读写和证据；不向调用者传播权限。"""
    lines = []

    def add(text, size, color, bold=False, fid=''):
        lines.extend((s, size, color, bold, fid) for s in wrap(text, width, size))

    first = next(iter(hits.values()))[0][1]
    symbol = ref.split('.', 1)[1]
    if 'endpoint' not in first and re.fullmatch(r'[\w.$]+', symbol) and '(' in first.get('sig', '('):
        symbol += '()'
    add(first['sig'] if detail else symbol, 19, INK, True)
    for fid, occurrences in hits.items():
        if fid not in colors:
            nums = ' / '.join(str(n) for n, _ in occurrences)
            add(f'背景   {fid}  ·  {nums}', 15, GREY, fid=fid)
            continue
        for n, step in occurrences:
            action = step['action']
            if detail and step['sig'] != first['sig']:
                add(step['sig'], 17, INK, True, fid)
            prefix = step['via'] if detail else fid
            lead = f'{n:02}    {prefix}   ·   {action}   '
            if n == 1 and not detail:
                lead += '·  入口    '
            add(lead+step['duty'], 16, colors[fid], action != '复用', fid)
            for text in access_labels(step, short=not detail):
                add(text, 15, PURPLE, fid=fid)
            if detail and 'evidence' in step:
                add('依据：'+step['evidence'], 15, RUST, fid=fid)
    return lines


def columns(data, files, targets, detail):
    """显式层名优先；无分层的纯本地场景只画一列。文件返回时不换列。"""
    layers = {}
    for fid in targets:
        steps = data['features'][fid]['steps']
        side = '请求方' if any(s['via'] == 'HTTP' for s in steps) else '实现'
        for step in steps:
            if step['via'] == 'HTTP':
                side = '接收方'
            mid = step['ref'].partition('.')[0]
            layers.setdefault(mid, data['modules'][mid].get('layer', side))
    first = next(iter(layers.values()))
    cols = [[], []]
    for mid in files:
        layer = layers.setdefault(mid, data['modules'][mid].get('layer', first))
        cols[0 if detail or layer == first else 1].append(mid)
    return [c for c in cols if c], layers


def routes(data, targets):
    # 同一个有向关系只描一次，同时记录所属功能和各次进入的步骤号。
    edges = {}
    for fid in targets:
        f = data['features'][fid]
        refs = [identity(step) for step in f['steps']]
        for i, j, tag in relations(fid, f):
            key = (refs[i-1], refs[j-1], tag)
            edges.setdefault(key, {}).setdefault(fid, []).append(f'{i}→{j}')
    return edges


def layout(data, files, cols, layers, edges, card, colors, detail):
    """先量文件与行高，再按各行实际扇入扇出分配端口和外侧轨道。"""
    sides = {ref: i for i, col in enumerate(cols) for mid in col for ref in files[mid]}
    ports = defaultdict(list)
    for edge in edges:
        a, b, _ = edge
        for ref in (a, b):
            ports[ref, sides[a] != sides[b]].append(edge)
    cards, centers = {}, {}
    for col in cols:
        y = 0
        for mid in col:
            module = data['modules'][mid]
            heading = f'{mid}   /   {module["path"]}'
            subtitle = layers[mid]+'   ·   '+module['role']
            h = 20 + 25*len(list(wrap(heading, card-36, 18))) + 23*len(list(wrap(subtitle, card-36, 16)))
            rows = []
            cards[mid] = (y, h, heading, subtitle, rows)
            y += h
            for ref, hits in files[mid].items():
                lines = node_lines(ref, hits, card-36, colors, detail)
                text_h = sum(size+6 for _, size, *_ in lines)
                fan = max(len(ports[ref, False]), len(ports[ref, True]))
                height = max(text_h+20, fan*26+12)
                rows.append((ref, lines, height, (height-text_h)//2))
                centers[ref] = y + height//2
                y += height
            y += 18
    loc = {}
    for (ref, _), fan in ports.items():
        fan.sort(key=lambda e: centers[e[1] if e[0] == ref else e[0]])
        for i, edge in enumerate(fan):
            loc[ref, edge] = centers[ref] + (2*i+1-len(fan))*13
    tracks, ends = {}, [[], []]
    for edge in sorted(edges, key=lambda e: min(loc[e[0], e], loc[e[1], e])):
        a, b, _ = edge
        if sides[a] != sides[b]:
            continue
        start, end = sorted((loc[a, edge], loc[b, edge]))
        lane = ends[sides[a]]
        slot = next((i for i, stop in enumerate(lane) if stop+9 < start), len(lane))
        if slot == len(lane):
            lane.append(end)
        lane[slot] = end
        tracks[edge] = slot
    margins = [126 + 14*len(side) if side else 30 for side in ends]
    return cards, sides, loc, tracks, margins


def connectors(p, edges, layout_info, top, card, gap, colors):
    """跨列仅经过中缝，同列在卡片外侧折返，连接点始终落在符号行。"""
    _, sides, loc, tracks, margins = layout_info
    for edge, hits in edges.items():
        a, b, tag = edge
        side = sides[a]
        sign = 1 if side == 0 else -1
        y, v = top+loc[a, edge], top+loc[b, edge]
        color = colors[next(iter(hits))] if len(hits) == 1 else GREY
        if side != sides[b]:
            x = margins[0]+card+side*gap
            u = x+sign*gap
            mid = x+sign*((gap-112)//2)
            line = f'M{x} {y} C{mid} {y} {mid} {v} {u-sign*112} {v} H{u-sign*11}'
        else:
            x = u = margins[0]+side*(2*card+gap)
            outer = x-sign*(115+tracks[edge]*14)
            line = f'M{x} {y} H{outer} V{v} H{u-sign*11}'
        p.group(hits, edge=tag, **{'from': a, 'to': b})
        visits_text = '；'.join(fid+' '+', '.join(pairs) for fid, pairs in hits.items())
        p.tags.append(f'<title>{escape(a)} → {escape(b)} · {escape(tag)} · {visits_text}</title>')
        for stroke, width in [(WHITE, 5), (color, 2.3)]:
            p.tags.append(f'<path d="{line}" fill="none" stroke="{stroke}" stroke-linejoin="round" stroke-width="{width}"/>')
        tip = u-sign*11
        p.tags.append(f'<path d="M{u} {v} L{tip} {v-5} L{tip} {v+5} Z" fill="{color}"/>')
        p.rect(x-3, y-3, 6, 6, color, 3)
        tw = round(units(tag)*14)+10
        tx = u-sign*(16+tw//2)
        p.rect(tx-tw//2, v-10, tw, 20, WHITE, 4)
        p.label(tx, v+5, tag, 14, color, True, 'middle')
        p.end()


def board(data, targets, *, detail=False):
    ids = list(targets)
    if not detail:
        ids.extend(fid for fid, f in data['features'].items() if f['scope'] == 'context')
    files = visits(data, ids)
    edges = routes(data, targets)
    colors = {fid: PALETTE[i % len(PALETTE)] for i, fid in enumerate(targets)}
    cols, layers = columns(data, files, targets, detail)
    card, gap = (494, 202) if len(cols) == 2 else (992, 0)
    plan = layout(data, files, cols, layers, edges, card, colors, detail)
    cards, _, _, _, margins = plan
    w = sum(margins)+card*len(cols)+gap
    title = (targets[0]+'   /   '+data['features'][targets[0]]['goal'] if detail else
             '功能实现追踪图   /   '+data['title'])
    p = Diagram(w, title, data, '一个文件一个框，行内编号对应步骤。沿标注箭头读关系，紫色为直接读写。虚线以下为汇总与验收。')
    y = p.y
    for fid in ids:
        f = data['features'][fid]
        p.group([fid], feature=fid)
        if fid in colors:
            prefix = '需求：' if detail else fid+'   '+f['goal']+'   /   '
            y = p.lines(28, y+19, prefix+f.get('requirement', '需求待核实'), w-56, 19, colors[fid], True)
        else:
            y = p.lines(28, y+13, '背景   '+fid+'   '+f['goal']+'   ·   仅供对照，不授权修改', w-56, 15, GREY)
        p.end()
    top = bottom = y+8
    for side, col in enumerate(cols):
        x = margins[0]+side*(card+gap)
        for mid in col:
            offset, height, heading, subtitle, rows = cards[mid]
            y = top+offset
            fids = members(files[mid])
            color = BLUE if layers[mid] == layers[cols[0][0]] else TEAL
            if not any(fid in colors for fid in fids):
                color = GREY
            p.group(fids, module=mid)
            p.rect(x, y, card, height, color, 9)
            p.rect(x, y+height-10, card, 10, color)
            t = p.lines(x+18, y+26, heading, card-36, 18, WHITE, True)
            p.lines(x+18, t, subtitle, card-36, 16, WHITE)
            y += height
            for i, (ref, lines, rh, pad) in enumerate(rows):
                hits = files[mid][ref]
                p.group(hits, ref=ref)
                active = [step for fid in hits if fid in colors for _, step in hits[fid]]
                fill = WHITE if i % 2 else PALE
                if active and all(s['action'] in ('新增', '修改') for s in active):
                    fill = MINT
                p.rect(x, y, card, rh, fill, 0, RULE)
                t = y+pad
                for value, size, shade, bold, fid in lines:
                    if fid:
                        p.group([fid], visit=fid)
                    p.label(x+18, t+size, value, size, shade if active else GREY, bold)
                    if fid:
                        p.end()
                    t += size+6
                p.end()
                y += rh
            p.end()
            bottom = max(bottom, y)
    connectors(p, edges, plan, top, card, gap, colors)
    y = bottom+27
    p.tags.append(f'<path d="M28 {y} H{w-28}" stroke="{PURPLE}" stroke-width="2" stroke-dasharray="7 5"/>')
    p.label(28, y+36, '数据与验收   /   预期条件，不代表实测通过', 19, PURPLE, True)
    y += 55
    for fid in targets:
        f = data['features'][fid]
        p.group([fid], result=fid)
        y = p.lines(28, y+20, fid+'   '+f['goal'], w-56, 18, colors[fid], True)
        for key, label, shade in [('result', '结果', INK), ('failures', '恢复', RUST), ('forbidden', '禁止', RUST),
                                  ('reads', '读取', PURPLE), ('writes', '写入', PURPLE)]:
            y = p.lines(28, y, label+'   '+f[key], w-56, 16, shade)
        for key, value in f['checks'].items():
            y = p.lines(28, y, key+'   '+value, w-56, 16, TEAL)
        for path, checks in f.get('test_files', {}).items():
            y = p.lines(28, y, path+'   ·   '+', '.join(checks), w-56, 15, GREY)
        p.end()
    return p.finish(y+19)


def load_document(source, *, strict=False, include=(), relation_file=None):
    """只合并命令行点名的文件，不跟随输入中给出的路径读取源码或其他 JSON。"""
    def read(path):
        doc = json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
        validate(doc, strict=strict)
        return doc

    data = read(source)
    by_path = {m['path']: mid for mid, m in data['modules'].items()}
    for path in include:
        part = read(path)
        for key in ('mode', 'basis'):
            require(data[key] == part[key], f'{path.name} 的 {key} 与主输入不一致')
        for mid, module in part['modules'].items():
            owner = by_path.setdefault(module['path'], mid)
            require(owner == mid, f'{path.name} 同一文件的模块 ID 冲突：{module["path"]}（{owner} / {mid}）')
            require(data['modules'].setdefault(mid, module) == module, f'{path.name} 模块定义冲突：{mid}')
        for fid, feature in part['features'].items():
            require(fid not in data['features'], f'{path.name} 功能 ID 重复：{fid}')
            data['features'][fid] = feature
    targets = [fid for fid, f in data['features'].items() if f['scope'] == 'target']
    if relation_file is not None:
        table = json.loads(relation_file.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
        require(isinstance(table, dict) and set(table) == set(targets), '外部关系表必须恰好覆盖全部本次功能')
        for fid in targets:
            feature = data['features'][fid]
            require('edges' not in feature, fid+' 内联 edges 和外部关系表不能同时提供')
            feature['edges'] = table[fid]
            relations(fid, feature)
    return data, targets


def diagrams(data, targets):
    return {'overview': board(data, targets), 'matrix': matrix(data),
            **{fid: board(data, [fid], detail=True) for fid in targets}}


def export(data, targets, output, *, html=False):
    views = diagrams(data, targets)
    files = {key+'.svg': value for key, value in views.items()}
    if html:
        if __package__:
            from .gallery import gallery
        else:
            # 直接运行技能脚本时从自身目录加载，兼容 python -I。
            import sys
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from gallery import gallery
        files['index.html'] = gallery(data, views, visits(data, data['features']))
    for name in files:
        require(not (output/name).exists(), '已有同名文件，请换一个输出目录：'+name)
    output.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        with (output/name).open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(content)
        print(name)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--relations', type=Path, help='功能 ID 到完整关系数组的独立 JSON 表')
    cli.add_argument('--include', action='append', default=[], type=Path, help='合并同基点输入，可重复传入')
    cli.add_argument('--strict', action='store_true', help='要求需求、逐步访问与读写摘要齐备')
    cli.add_argument('--html', action='store_true', help='附带可离线高亮及反查的单文件图册')
    args = cli.parse_args()
    try:
        data, targets = load_document(args.input, strict=args.strict, include=args.include, relation_file=args.relations)
        export(data, targets, args.output, html=args.html)
    except (KeyError, AttributeError, TypeError, ValueError, OSError, ImportError) as exc:
        cli.error(f'生成失败：{exc}')


if __name__ == '__main__':
    main()
