"""从 FITD 输入生成分层追踪总图、模块矩阵与每个目标功能的明细 SVG。"""
import argparse
import json
import re
import unicodedata
from html import escape
from pathlib import Path

INK, GREY, RULE = '#102b42', '#465f72', '#d5e1e7'
TEAL, BLUE, RUST = '#006859', '#244f96', '#9a4617'
MINT, PALE, WARM, WHITE = '#e0f5ed', '#f2f6fa', '#fff0da', '#ffffff'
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


def validate(data, *, strict=False):
    require(isinstance(data, dict), '根节点应为对象')
    for key in ('modules', 'features'):
        require(isinstance(data.get(key), dict) and data[key], key+' 应为非空对象')
    fields(data, 'title mode basis')
    require(data['mode'] in ('design', 'actual'), 'mode 应为 design 或 actual')
    for name, m in data['modules'].items():
        require(name.strip() and name.isprintable() and '.' not in name, '模块 ID 应为不含点的单行文本')
        fields(m, 'path role')
        if 'layer' in m:
            fields(m, 'layer')
            require(len(m['layer']) <= 15 and len(m['layer'].split()) <= 2, '请用简短的分层名称')
        require(not re.search(r'(^/|\\|:|(^|/)\.\.(/|$))', m['path']), '请用项目相对路径')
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
            require(module in data['modules'] and symbol.strip(), '未知模块或符号：' + s['ref'])
            validate_access(s)
            if 'endpoint' in s:
                fields(s, 'endpoint')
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
        if main and strict:
            operations = {a['op'] for step in f['steps'] for a in step['access']}
            for op in ('read', 'write'):
                summary = f[op+'s'].strip()
                require((summary != '无') == (op in operations),
                        f'{fid} 的 {op}s 与逐步 access 不一致；无此类访问时摘要写「无」')
    require(targets, '至少指定一个本次功能 target')
    return targets


def wrap(text, width, size):
    lines, line, length = [], '', 0
    for char in text:
        weight = 1.04 if unicodedata.east_asian_width(char) in ('W', 'F') else .67
        if line and (length+weight)*size > width:
            lines.append(line)
            line, length = '', 0
        line += char
        length += weight
    return lines + [line]


class Diagram:
    def __init__(self, width, title, data):
        self.w = width
        kind = '设计' if data['mode'] == 'design' else '实装'
        self.tags = [f'<title>{escape(title)}</title>']
        self.rect(0, 0, width, 7, TEAL)
        y = self.lines(28, 43, f"FITD    /    {kind}    ·    {data['basis']}", width-56, 17, TEAL, True)
        self.y = self.lines(28, y+21, title, width-56, 30, INK, True) + 2

    def rect(self, x, y, w, h, fill, r=0):
        self.tags.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    def label(self, x, y, text, size, color=INK, bold=False, anchor='start'):
        self.tags.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                         f'font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(text)}</text>')

    def lines(self, x, y, text, width, size, color=INK, bold=False):
        for line in wrap(text, width, size):
            self.label(x, y, line, size, color, bold)
            y += size+8
        return y

    def count(self, x, y, n, color):
        self.rect(x-15, y-15, 30, 30, color, 15)
        self.label(x, y+6, str(n), 15, WHITE, True, 'middle')

    def finish(self):
        h = self.y+18
        return '\n'.join([f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{h}" '
                          f'viewBox="0 0 {self.w} {h}" role="img" font-family="{FONT}">',
                          '<rect width="100%" height="100%" fill="white"/>', *self.tags, '</svg>', ''])


def matrix(data):
    features = list(data['features'].items())
    left, cell = 284, 298
    w = left+cell*len(features)+56
    p = Diagram(w, '模块 × 功能   /   '+data['title'], data)
    y = p.y
    h = 58+29*max(len(wrap(f['goal'], cell-32, 20)) for _, f in features)
    p.rect(28, y, w-56, h, INK, 9)
    p.label(46, y+32, '文件与职责', 20, WHITE, True)
    p.label(46, y+62, '按列内编号追踪一次操作', 16, '#ccdee9')
    for i, (fid, f) in enumerate(features):
        x = 28+left+i*cell
        target = f['scope'] == 'target'
        p.rect(x, y+10, 1, h-20, GREY)
        p.label(x+16, y+31, fid+('   本次' if target else '   背景'), 17, '#89f4cf' if target else '#ccdee9', True)
        p.lines(x+16, y+62, f['goal'], cell-32, 20, WHITE, True)
    y += h
    names = [m['path'].split('/')[-1] for m in data['modules'].values()]
    for n, (mid, module) in enumerate(data['modules'].items()):
        cells = []
        path = names[n] if names.count(names[n]) == 1 else module['path']
        heights = [len(wrap(path,left-30,18))*26+len(wrap(module['role'],left-30,16))*24+24]
        for _, f in features:
            entries = []
            for rank, step in enumerate(f['steps'], 1):
                mod, _, symbol = step['ref'].partition('.')
                if mod == mid:
                    val = step.get('endpoint', symbol)
                    entries.append((rank, val, len(wrap(val,cell-64,16))*24+12))
            heights.append(14+sum(v[2] for v in entries))
            cells.append(entries)
        h = max(heights)
        p.rect(28, y, w-56, h, PALE if n%2==0 else WHITE)
        t = p.lines(43, y+29, path, left-30, 18, INK, True)
        p.lines(43, t, module['role'], left-30, 16, GREY)
        for i, entries in enumerate(cells):
            x = 28+left+i*cell
            target = features[i][1]['scope']=='target'
            if target:
                p.rect(x, y, cell, h, MINT if n%2==0 else '#f2fbf7')
            p.rect(x, y, 1, h, RULE)
            if not entries:
                p.label(x+21, y+h//2+6, '—', 19, GREY)
            t = y+(h-heights[i+1]+14)//2
            for rank, label, row in entries:
                p.count(x+26, t+18, rank, TEAL if target else BLUE)
                p.lines(x+51, t+24, label, cell-64, 16, TEAL if target else INK, True)
                t += row
        y += h
        p.rect(28, y-1, w-56, 1, RULE)
    p.y = p.lines(28, y+33, '数字是各列的顺序，横线表示未参与。背景只供理解，不授权修改。', w-56, 17, GREY)
    return p.finish()


def trace(data, fid):
    f = data['features'][fid]
    p = Diagram(1140, fid+'   /   '+f['goal'], data)
    y = p.y
    if 'requirement' in f:
        y = p.lines(30, y+16, '需求：'+f['requirement'], 1080, 18, TEAL, True) + 8
    p.rect(28, y, 1084, 48, INK, 8)
    for x, text in [(44,'顺序'),(110,'接收方式与位置'),(410,'函数签名或绑定 · 本步职责'),(1016,'动作')]:
        p.label(x, y+31, text, 17, WHITE, True)
    y += 48
    for i, s in enumerate(f['steps'], 1):
        action = s['action']
        color, fill = { '复用':(BLUE, PALE), '待定':(RUST,WARM), '修改':(TEAL,MINT), '新增':(TEAL,MINT) }[action]
        path = data['modules'][s['ref'].split('.')[0]]['path']
        a = [(s['via'],17,color,True),(path,16,GREY,False)]
        b = [(s['sig'],18,INK,True),(s['duty'],17,GREY,False)]
        for label in access_labels(s):
            # Wrap a long condition as a unit instead of splitting its field names.
            field, sep, condition = label.partition('  ·  ')
            pieces = (field, '条件：'+condition) if sep and len(wrap(label, 580, 15)) > 1 else (label,)
            b.extend((part, 15, '#674096', False) for part in pieces)
        if 'evidence' in s:
            b.append(('依据：'+s['evidence'],15,RUST,False))
        def block_height(rows, width):
            return sum(len(wrap(val,width,size))*(size+8) for val,size,_,_ in rows)
        h = max(block_height(a,285),block_height(b,600))+29
        p.rect(28, y, 1084, h, fill if action!='复用' else (PALE if i%2 else WHITE))
        p.rect(28,y+h-1,1084,1,RULE)
        if i>1:
            p.rect(60,y,2,h//2-23,GREY)
            p.tags.append(f'<path d="M 55 {y+h//2-25} h 12 l -6 8 z" fill="{GREY}"/>')
        if i<len(f['steps']):
            p.rect(60,y+h//2+15,2,h-h//2-15,GREY)
        p.count(61,y+h//2,i,color)
        for x, width, rows in [(110,285,a),(410,600,b)]:
            t = y+31
            for val, size, shade, bold in rows:
                t = p.lines(x,t,val,width,size,shade,bold)
        p.rect(1005,y+h//2-17,75,34,color,7)
        p.label(1042,y+h//2+6,action,17,WHITE,True,'middle')
        y += h
    for title, value, shade in [('成功回传',f['result'],TEAL),('拒绝与恢复',f['failures'],RUST),
                                ('读取',f['reads'],BLUE),('写入',f['writes'],BLUE),('禁止',f['forbidden'],RUST),
                                *((k,v,TEAL) for k,v in f['checks'].items())]:
        y += 28
        y1 = p.lines(42,y,title,152,17,shade,True)
        y2 = p.lines(215,y,value,876,17)
        y = max(y1,y2)-10
        p.rect(28,y,1084,1,RULE)
    p.y = y
    return p.finish()


def overview(data, targets):
    """One swimlane map per selected action, all in one self-contained SVG."""
    left, span, gap = 168, 1284, 64
    right = left + span
    p = Diagram(1480, '功能实现追踪图（FITD）  /  ' + data['title'], data)
    p.y = p.lines(28, p.y + 3, '实线追踪调用，紫色文字标出直接读写。虚线只作汇总或验收核对。分隔线下方是同模块的背景功能。', 1424, 18, GREY) + 15
    amber = ('#91460c', '#fff4e1')
    stages = [(BLUE, '#edf4ff'), (TEAL, '#e8f7f0')]
    purple = ('#674096', '#f4effc')
    modules = data['modules']
    filenames = [m['path'].split('/')[-1] for m in modules.values()]

    def filename(mid):
        path = modules[mid]['path']
        name = path.split('/')[-1]
        return path if filenames.count(name) > 1 else name

    def symbol(step):
        return step.get('endpoint') or step['ref'].split('.', 1)[1] + '()'

    def band(y, height, label, palette):
        color, tint = palette
        p.rect(22, y-16, 1438, height+32, tint, 13)
        p.rect(22, y-16, 127, height+32, color, 12)
        lines = [s for part in label.split() for s in wrap(part, 111, 18)]
        for i, line in enumerate(lines):
            p.label(85, y + height//2 + 6 + (2*i+1-len(lines))*14, line, 18, WHITE, True, 'middle')

    def arrow(x, y, end, bottom, label, color, dashed=False):
        dx, dy = (end > x)-(end < x), (bottom > y)-(bottom < y)
        dash = ' stroke-dasharray="6 5"' if dashed else ''
        a, b = end-dx*12, bottom-dy*12
        p.tags.append(f'<path d="M{x} {y} L{a} {b}" stroke="{color}" stroke-width="2.5"{dash}/>')
        p.tags.append(f'<path d="M{end} {bottom} L{a+6*dy} {b+6*dx} L{a-6*dy} {b-6*dx} Z" fill="{color}"/>')
        if dy:
            p.label(x+15, (y+bottom)//2+5, label, 16, color, True)
        else:
            parts = wrap(label, gap-6, 15)
            for i, part in enumerate(parts):
                p.label((x+end)//2, y-10-20*(len(parts)-i-1), part, 15, color, True, 'middle')

    def row_lines(rows, width):
        # Break before a whole identifier or path, not in the middle of a function name.
        for value, size, color, bold in rows:
            tokens = re.findall(r'(?:[A-Za-z0-9_./():?-]+|.)[，。；、！？]*', value)
            line = ''
            for token in tokens:
                if line and len(wrap(line+token, width, size)) > 1:
                    yield line.rstrip(), size, color, bold
                    line = ''
                parts = wrap((line+token).lstrip(), width, size)
                for part in parts[:-1]:
                    yield part, size, color, bold
                line = parts[-1]
            if line:
                yield line, size, color, bold

    def height(rows, width):
        return sum(size+8 for _, size, _, _ in row_lines(rows, width))

    def write(x, y, rows, width):
        for line, size, shade, bold in row_lines(rows, width):
            p.label(x, y, line, size, shade, bold)
            y += size+8

    def pair(y, name, palette, first, second, reverse=False):
        width = (span-gap)//2
        blocks = (second, first) if reverse else (first, second)
        h = max(height(rows, width-34) for rows in blocks) + 25
        band(y, h, name, palette)
        for x, rows in zip((left, right-width), blocks):
            p.rect(x, y, width, h, WHITE, 9)
            write(x+17, y+32, rows, width-34)
        return y+h

    def card(step, width):
        mid = step['ref'].split('.')[0]
        action = step['action']
        accent = {'复用': INK, '修改': TEAL, '新增': TEAL, '待定': RUST}[action]
        body = [(symbol(step), 17, accent, True), (action+' · '+step['duty'], 16, GREY, False)]
        body.extend((text, 15, purple[0], True) for text in access_labels(step, short=True))
        notes = [(key+'  '+fn, 15, GREY, False) for key, fn in background.get(mid, [])]
        head = wrap(filename(mid), width-57, 16)
        return head, body, notes

    for fid in targets:
        f = data['features'][fid]
        active = {s['ref'].split('.')[0] for s in f['steps']}
        background = {}
        contexts = [('只作背景，不授权修改', 19, GREY, True)]
        for key, other in data['features'].items():
            if other['scope'] != 'context':
                continue
            separate = []
            for step in other['steps']:
                mid = step['ref'].split('.')[0]
                if mid in active:
                    background.setdefault(mid, []).append((key, symbol(step)))
                else:
                    separate.append(filename(mid)+' · '+symbol(step))
            contexts.append(('   /   '.join([key+'  '+other['goal'], *separate]), 16, GREY, False))
        goals = [(fid+'   '+f['goal'], 22, amber[0], True)]
        if 'requirement' in f:
            goals.append(('需求：'+f['requirement'], 17, INK, True))
        goals.append(('成功：'+f['result'], 17, INK, False))
        limits = [('范围边界', 19, RUST, True), (f['forbidden'], 16, INK, False)]
        if len(contexts) > 1:
            limits += contexts
        bottom = pair(p.y, '功能目标', amber, goals, limits)

        # Preserve the declared order. Split long layers rather than shrinking labels.
        groups = []
        inferred = '请求方' if any(s['via']=='HTTP' for s in f['steps']) else '功能实现'
        for n, step in enumerate(f['steps'], 1):
            if step['via'] == 'HTTP':
                inferred = '服务端'
            mod = modules[step['ref'].split('.')[0]]
            label = mod.get('layer', inferred)
            if not groups or groups[-1][0] != label or len(groups[-1][1]) == 4:
                groups.append((label, []))
            groups[-1][1].append((n, step))
        for r, (layer, steps) in enumerate(groups):
            reverse = bool(r%2)
            width = (span-gap*(len(steps)-1))//len(steps)
            color, tint = stages[r%2]
            y = bottom+72
            cards = [card(s, width) for _, s in steps]
            body_h = max(24*len(title)+height(body, width-28) for title, body, _ in cards)
            note_h = max(height(notes, width-28) for _, _, notes in cards)
            h = max(122, 40+body_h+(note_h+13 if note_h else 0))
            band(y, h, layer, (color, tint))
            port = right-116 if reverse else left+116
            arrow(port, bottom, port, y, steps[0][1]['via'], color)
            for j, ((n, step), (title, body, notes)) in enumerate(zip(steps, cards)):
                x = right-width-j*(width+gap) if reverse else left+j*(width+gap)
                p.rect(x, y, width, h, WHITE, 10)
                p.count(x+25, y+26, n, color)
                for line_no, line in enumerate(title):
                    p.label(x+47, y+32+24*line_no, line, 16, INK, True)
                write(x+14, y+43+24*len(title), body, width-28)
                if notes:
                    p.rect(x+14, y+body_h+34, width-28, 1, RULE)
                    write(x+14, y+body_h+56, notes, width-28)
                if j:
                    end = x+width if reverse else x
                    start = end+gap if reverse else end-gap
                    arrow(start, y+h//2, end, y+h//2, step['via'], color)
            bottom = y+h

        state = [('数据访问边界', 20, purple[0], True), ('读取：'+f['reads'], 16, INK, False),
                 ('写入：'+f['writes'], 16, INK, False), ('失败：'+f['failures'], 16, GREY, False)]
        tests = [('验收要求   /   '+fid+'   ·   非实测结果', 19, purple[0], True)]
        tests += [(key+'   '+case, 16, INK, False) for key, case in f['checks'].items()]
        tests += [(path+'   ·   '+', '.join(ids), 15, GREY, False) for path, ids in f.get('test_files', {}).items()]
        y = bottom+72
        last_left = bool((len(groups)-1)%2)
        end = pair(y, '数据与验收', purple, state, tests, not last_left)
        port = left+116 if last_left else right-116
        arrow(port, bottom, port, y, '汇总', purple[0], True)
        a = left+(span-gap)//2
        start, stop = (a+gap, a) if last_left else (a, a+gap)
        arrow(start, (y+end)//2, stop, (y+end)//2, '核验', purple[0], True)
        p.y = end+48
    p.y -= 22
    return p.finish()


def load_document(source, *, strict=False):
    data = json.loads(source.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
    return data, validate(data, strict=strict)


def diagrams(data, targets):
    return {'overview': overview(data, targets), 'matrix': matrix(data),
            **{fid: trace(data, fid) for fid in targets}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--strict', action='store_true', help='要求需求、逐步访问与读写摘要齐备')
    args = cli.parse_args()
    try:
        data, targets = load_document(args.input, strict=args.strict)
        charts = diagrams(data, targets)
        args.output.mkdir(parents=True, exist_ok=True)
        for name in charts:
            require(not (args.output/(name+'.svg')).exists(), '已有同名图，请换一个输出目录')
        for name, image in charts.items():
            with (args.output/(name+'.svg')).open('x', encoding='utf-8', newline='\n') as file:
                file.write(image)
            print(name+'.svg')
    except (KeyError, AttributeError, TypeError, ValueError, OSError) as exc:
        cli.error(f'生成失败：{exc}')


if __name__ == '__main__':
    main()
