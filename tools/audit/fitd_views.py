"""Accessible, self-contained SVG views. All labels are text, never raw markup."""
from html import escape
import unicodedata

INK = '#122d45'
MUTED = '#486479'
TEAL = '#006a61'
BLUE = '#33579f'
BRONZE = '#935214'
RULE = '#dbe5eb'
WHITE = '#ffffff'
PALE = '#e3f5ef'
FONT = 'Inter,Segoe UI,Microsoft YaHei,Noto Sans CJK SC,sans-serif'
MONO = 'Consolas,SFMono-Regular,Liberation Mono,monospace'


def wrap(text, width, size):
    lines, current, used = [], '', 0
    for c in text:
        units = 1.04 if unicodedata.east_asian_width(c) in ('W','F') else .68
        if current and (used + units) * size > width:
            lines.append(current)
            current, used = '', 0
        current += c
        used += units
    return lines + [current]


class Svg:
    def __init__(self, w, title, desc):
        self.w = w
        self.lines = [f'<title>{escape(title)}</title>', f'<desc>{escape(desc)}</desc>']

    def rect(self, x, y, w, h, fill, r=0):
        self.lines.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    def label(self, x, y, value, size=18, color=INK, bold=False, mono=False, anchor='start'):
        weight = 700 if bold else 400
        self.lines.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
                          f'font-family="{MONO if mono else FONT}" text-anchor="{anchor}">{escape(value)}</text>')

    def dot(self, x, y, n, color):
        self.rect(x-13, y-13, 26, 26, color, 13)
        self.label(x, y+5, str(n), 15, WHITE, True, True, 'middle')

    def finish(self, height):
        self.lines.insert(2, f'<rect width="100%" height="100%" fill="{WHITE}"/>')
        return '\n'.join([f'<svg xmlns="http://www.w3.org/2000/svg" role="img" width="{self.w}" '
                          f'height="{height}" viewBox="0 0 {self.w} {height}">', *self.lines, '</svg>'])


def matrix(spec):
    cols = list(spec['features'].items())
    left, cell, pad = 252, 248, 24
    w = left + cell * len(cols) + pad * 2
    title = '模块 × 功能'
    p = Svg(w, title, '每一列是一项功能。圆点中的数字是该功能的调用顺序；横读一行为模块的职责集合。')
    p.label(pad, 36, 'FITD  /  01     FUNCTION MATRIX', 16, TEAL, True, True)
    p.label(pad, 81, title, 33, INK, True)
    y = 113
    for line in wrap(spec['title'], w-2*pad, 19):
        p.label(pad, y, line, 19, MUTED)
        y += 28
    headers = [wrap(f['goal'], cell-32, 19) for _,f in cols]
    ids = [wrap(fid, cell-32, 16) for fid, _ in cols]
    offset = 21 * (max(map(len, ids))-1)
    h = 54 + offset + 26 * max(map(len, headers))
    p.rect(pad, y, w-2*pad, h, INK, 9)
    p.label(pad+16, y+32, '模块 / 文件', 20, WHITE, True)
    p.label(pad+16, y+58, '横向看职责，纵向看功能', 16, '#c4d9e9')
    for i,(fid, f) in enumerate(cols):
        x = pad + left + i * cell
        p.rect(x, y+12, 1, h-24, MUTED)
        for j, line in enumerate(ids[i]):
            p.label(x+16, y+28+j*21, line, 16, '#88e6ca', True, True)
        for j, line in enumerate(headers[i]):
            p.label(x+16, y+58+offset+j*26, line, 19, WHITE, True)
    y += h
    # Sort by first position within a flow, leaving ties in the declared order.
    def rank(m):
        return min(n for _,f in cols for n,s in enumerate(f['steps']) if s['ref'].split('.')[0] == m)
    for index, name in enumerate(sorted(spec['modules'], key=rank)):
        fields = spec['modules'][name]
        files = wrap(fields['path'].split('/')[-1], left-24, 17)
        ids = wrap(name, left-24, 15)
        h = max(73, 24+22*(len(files)+len(ids)))
        cells = []
        for _,f in cols:
            parts = []
            for n,s in enumerate(f['steps'],1):
                mod, method = s['ref'].split('.')
                if mod != name:
                    continue
                if s['via'] == 'http':
                    verb, url = s['signature'].split(' ',1)
                    lines = [verb, *wrap(url,cell-53,16)]
                else:
                    lines = wrap(method,cell-53,16)
                parts.append((n, lines, s['via']))
            cells.append(parts)
            h = max(h, 16+sum(17+21*len(lines) for _,lines,_ in parts))
        p.rect(pad, y, w-2*pad, h, '#f2f7fa' if index%2 == 0 else WHITE)
        p.rect(pad, y+h-1, w-2*pad, 1, RULE)
        t = y + (h-22*(len(files)+len(ids)))//2 + 17
        for val in files:
            p.label(pad+14, t, val, 17, INK, True, True)
            t += 22
        for val in ids:
            p.label(pad+14, t, val, 15, MUTED, False, True)
            t += 22
        for i,parts in enumerate(cells):
            x = pad + left + i * cell
            p.rect(x, y, 1, h, RULE)
            if not parts:
                p.label(x+20, y+h//2+5, '—', 18, MUTED)
            t = y + (h-sum(17+21*len(lines) for _,lines,_ in parts))//2 + 19
            for n, lines, via in parts:
                color = BRONZE if via == 'http' else TEAL if via == 'entry' else BLUE
                p.dot(x+24, t, n, color)
                for j, val in enumerate(lines):
                    p.label(x+46, t+5+(2*j-len(lines)+1)*10, val, 16, color if via in ('entry','http') else INK, True, True)
                t += 17+21*len(lines)
        y += h
    for text in ['按编号顺读每一列。绿色 1 是入口，褐色是 HTTP 请求，横线表示未参与。',
                 '格内为函数名或路由；事件订阅、入参、返回值与失败处理见单功能图。']:
        for line in wrap(text,w-2*pad,17):
            y += 32
            p.label(pad, y, line, 17, MUTED)
    return p.finish(y+23)


def draw(spec, fid, f):
    w, pad, col = 1136, 28, 438
    names = {'entry':'操作入口','call':'调用','emit':'事件交接','http':'HTTP 请求','dispatch':'路由分派'}
    p = Svg(w, fid+' '+f['goal'], '数字顺序是请求方向，下面列出成功结果、失败边界与验收条件。')
    y = 40
    for line in wrap('FITD  /  02     '+fid,w-2*pad,17):
        p.label(pad,y,line,17,TEAL,True,True)
        y += 37
    for line in wrap(f['goal'],w-2*pad,32):
        p.label(pad,y+7,line,32,INK,True)
        y += 43
    for line in wrap(f['precondition'],w-2*pad,18):
        p.label(pad,y+1,line,18,MUTED)
        y += 30
    y += 5
    p.rect(pad,y,w-2*pad,45,INK,8)
    for x,title in [(pad+15,'步骤'),(pad+93,'接收模块'),(col+18,'函数签名 / 路由与职责')]:
        p.label(x,y+29,title,17,WHITE,True)
    y += 45
    for i,s in enumerate(f['steps'],1):
        via = s['via']
        color = BRONZE if via=='http' else TEAL if via in ('entry','emit') else BLUE
        module, method = s['ref'].split('.')
        path = spec['modules'][module]['path']
        signature = s['signature'] if via=='http' else method+s['signature']
        files = wrap(path,col-pad-109,16)
        sig = wrap(signature,w-pad-col-32,18)
        duties = wrap(s['duty'],w-pad-col-32,18)
        h = 32 + max((len(files)+1)*25,(len(sig)+len(duties))*25)
        p.rect(pad, y, w-2*pad, h, '#fff5e6' if via=='http' else '#f2f7fa' if i%2 else WHITE)
        p.rect(pad, y+h-1, w-2*pad, 1, RULE)
        x = pad+37
        if i > 1:
            p.rect(x-1,y,2,h//2-12,'#9fbac7')
        if i < len(f['steps']):
            p.rect(x-1,y+h//2+12,2,h-h//2-12,'#9fbac7')
        p.dot(x, y+h//2, i, color)
        x = pad+93
        p.label(x,y+31,names[via],16,color,True)
        for j,line in enumerate(files):
            p.label(x,y+57+23*j,line,16,INK,False,True)
        y0 = y+31
        for line in sig:
            p.label(col+18,y0,line,18,color,True,True)
            y0 += 25
        for line in duties:
            p.label(col+18,y0,line,18,INK)
            y0 += 25
        y += h
    for title, lines, color in [('成功回传',[f['success']],TEAL), ('失败边界',f['failures'],BRONZE),
                                 ('读',f['reads'],BLUE), ('写',f['writes'],BLUE),
                                 ('验收条件',[k+'  '+v['then'] for k,v in f['checks'].items()],TEAL)]:
        y += 28
        p.label(pad+12,y,title,18,color,True)
        if title in ('读','写'):
            groups = []
            for field in lines:
                candidate = (groups[-1] + '  ·  ' if groups else '') + field
                if not groups or len(wrap(candidate,w-2*pad-148,17)) > 1:
                    groups.append(field)
                else:
                    groups[-1] = candidate
            lines = groups or ['无']
        for val in lines:
            for line in wrap(val,w-2*pad-148,17):
                p.label(pad+137,y,line,17,INK)
                y += 26
        y -= 11
        p.rect(pad,y, w-2*pad,1,RULE)
    return p.finish(y+20)
