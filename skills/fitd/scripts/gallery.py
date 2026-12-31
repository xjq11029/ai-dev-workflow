"""FITD 单文件离线图册。只接收已校验的模型和渲染器生成的 SVG。"""
from html import escape


_STYLE = '''
*{box-sizing:border-box}
html{scroll-padding-top:4.5rem}
body{margin:0;background:#eef3f5;color:#102b42;font:16px/1.55 system-ui,"Microsoft YaHei",sans-serif}
header,nav,main{max-width:1520px;margin:auto;padding-inline:clamp(12px,3vw,36px);overflow-wrap:anywhere}
header{padding-block:20px 16px}
h1,h2,h3,p,dl,dd{margin:0}
h1{font-size:clamp(21px,3vw,30px)}h2{font-size:20px}
header b,a{color:#006859}p,small{color:#465f72;font-size:14px}
a{text-underline-offset:3px}a:hover{text-decoration-thickness:2px}
nav,nav div{display:flex;align-items:center;gap:20px;white-space:nowrap}
nav{position:sticky;top:0;z-index:1;background:#102b42;font-weight:600}
nav div{overflow:auto}nav a,nav label{padding-block:12px;color:white;text-decoration:none}
nav label{cursor:pointer;margin-left:auto;color:#94f5d8}nav a:hover{color:#94f5d8}
nav a:focus-visible,#actual:focus-visible~nav label{outline:2px solid white;outline-offset:-3px}
#actual{position:absolute;width:1px;height:1px;clip-path:inset(50%)}
nav label::before{content:'□ '}#actual:checked~nav label::before{content:'☑ '}
section{margin:18px 0;background:white;border:1px solid #d5e1e7}
section:target{border-color:#006859}
.chart{display:flex;align-items:center;flex-wrap:wrap;gap:8px;padding-top:14px}
.chart h2{margin-inline:18px 8px}
.chart a{max-width:100%;padding:6px 12px;border:1px solid #b8d3d0;border-radius:6px;text-decoration:none;font-size:15px}
.chart a:hover{background:#e0f5ed}
.chart .pick:target{background:#006859;border-color:#006859;color:white}
.canvas{width:100%;overflow:auto;margin-top:6px}
.canvas svg{display:block;max-width:100%;height:auto;margin:auto}
#files{padding:18px}#files p{margin-top:4px}
article{margin-top:20px}article:target h3{box-shadow:inset 4px 0 #006859}
h3,.row,.hit,.steps{display:flex;align-items:baseline;flex-wrap:wrap;gap:6px 12px}
h3{padding:9px 14px;background:#eaf0f5;font-size:16px}h3 a{color:#244f96}
code{font:inherit;font-family:Consolas,monospace;white-space:pre-wrap}
.row{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);padding:12px 14px;border-bottom:1px solid #d5e1e7}
dt{font-weight:600}dt small{display:block;font-weight:400}
.hit+.hit{margin-top:8px}.hit>div:first-child{flex:1 1 14em}.hit a{font-weight:600}
.steps{flex:1 1 15em;gap:5px;font-size:14px;font-variant-numeric:tabular-nums}
.steps span{border-radius:4px;padding:2px 7px;background:#f2f6fa}
.steps .change{color:#006859;background:#e0f5ed}.steps .pending{color:#9a4617;background:#fff0da}
.context{color:#536a79}article p{padding:6px 14px}
@media(max-width:720px){
 nav,nav div{gap:14px;font-size:14px}.chart{padding:10px 10px 0}.chart h2{margin:0 6px 0 0}
 #files{padding:12px}.row{grid-template-columns:1fr}h3,.row{padding:10px}.hit{gap:4px}
}
@media print{
 @page{margin:10mm}body{background:white}header,nav,#actual,.chart a{display:none}
 main{padding:0}section{display:block!important;border:0;margin:0;padding:0!important}
 section+section{break-before:page}h2,h3{break-after:avoid}.row{break-inside:avoid}
 .canvas{overflow:visible}.canvas svg{max-height:88vh}a{color:inherit;text-decoration:none}
}
'''

# Only the overview's sibling links can filter it. Print always shows the whole graph.
_SCREEN = '''
#actual:checked~main .canvas svg{max-width:none}
.pick:target~.canvas g[data-edge]{display:none}
.pick:target~.canvas g:is([data-module],[data-ref],[data-feature],[data-result],[data-visit]){opacity:.32}
'''


def _hit(fid, feature, visits, design, *, show_ref):
    target = feature['scope'] == 'target'
    name = escape(fid + ' · ' + feature['goal'])
    if target:
        name = f'本次 · <a href="#focus-{escape(fid)}" title="在总图中聚焦">{name}</a>'
    else:
        name = '背景 · ' + name
    if len(visits) > 1:
        name += f' <small>共 {len(visits)} 次</small>'
    steps = []
    for number, step in visits:
        action = step['action'] if target else ''
        change = action in ('修改', '新增')
        kind = 'change' if change else 'pending' if action == '待定' else ''
        text = ('拟' if change and design else '') + action
        suffix = ' · ' + escape(text) if text else ''
        if show_ref:
            suffix += f' · <code>{escape(step["ref"])}</code>'
        steps.append(f'<span class="{kind}">第 {number:02} 步{suffix}</span>')
    scope = 'target' if target else 'context'
    return (f'<div class="hit {scope}"><div>{name}</div>'
            f'<div class="steps">{"".join(steps)}</div></div>')


def _file_index(data, files):
    modules = data['modules']
    files = {mid: files.get(mid, {}) for mid in modules}
    design = data['mode'] == 'design'
    parts = [f'<section id="files"><h2>文件索引 · {len(files)} 个文件</h2>',
             '<p>用浏览器查找文件 ID、完整路径或函数。点选本次功能可聚焦总图，步骤号在各自功能内计数。'
             '背景和复用不代表允许修改。</p>']
    for i, mid in enumerate(sorted(files, key=lambda m: modules[m]['path']), 1):
        path = escape(modules[mid]['path'])
        parts.append(f'<article id="file-{i}"><h3><a href="#file-{i}"><code>{escape(mid)}</code></a>'
                     f'<code>{path}</code></h3>')
        if not files[mid]:
            parts.append('<p>没有记录关联步骤。</p></article>')
            continue
        parts.append('<dl>')
        for ref, hits in files[mid].items():
            name = ref.split('.', 1)[1]
            route = 'endpoint' in next(iter(hits.values()))[0][1]
            label = f'<code>{escape(name)}</code>'
            # A binding with multiple handlers must identify the handler at each visit.
            refs = {s['ref'] for visits in hits.values() for _, s in visits} if route else set()
            if len(refs) == 1:
                label += '<small><code>' + escape(next(iter(refs))) + '</code></small>'
            parts.append(f'<div class="row"><dt>{label}</dt><dd>')
            for fid, visits in hits.items():
                parts.append(_hit(fid, data['features'][fid], visits, design, show_ref=len(refs) > 1))
            parts.append('</dd></div>')
        parts.append('</dl></article>')
    parts.append('</section>')
    return ''.join(parts)


def gallery(data, views, files):
    """Return one offline HTML document, embedding each trusted SVG verbatim once."""
    picks = ['<a href="#overview">显示全部</a>']
    rules = [_SCREEN]
    for fid, feature in data['features'].items():
        if feature['scope'] != 'target':
            continue
        anchor = 'focus-' + escape(fid)
        picks.append(f'<a class="pick" id="{anchor}" href="#{anchor}">'
                     f'{escape(fid)} · {escape(feature["goal"])}</a>')
        # One exact token match per feature, independent of the number of files and edges.
        token = fid  # 校验器只允许 F- 后接数字。
        rules.append(f'#focus-{token}:target~.canvas g[data-features~="{token}"]'
                     '{display:inline;opacity:1}\n')

    labels = {'overview': '追踪总图', 'matrix': '模块矩阵'}
    links, sections = [], []
    for key, svg in views.items():
        anchor = escape(key)
        label = labels.get(key, anchor)
        links.append(f'<a href="#{anchor}">{label}</a>')
        controls = ''.join(picks) if key == 'overview' else ''
        if key in data['features']:
            label += ' · ' + escape(data['features'][key]['goal'])
        sections.append(f'<section class="chart" id="{anchor}" aria-label="{label}">'
                        f'<h2>{label}</h2>{controls}<div class="canvas" tabindex="0">{svg}</div></section>')
        if key == 'overview':
            links.append('<a href="#files">文件索引</a>')
            sections.append(_file_index(data, files))

    title = escape(data['title'])
    mode = '设计' if data['mode'] == 'design' else '实装'
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>FITD · {title}</title><style>{_STYLE}@media screen{{{''.join(rules)}}}</style></head>
<body><header><b>FITD · {mode}</b><h1>{title}</h1>
<p>选择本次功能以聚焦总图。点击「显示全部」恢复。虚线下方是汇总与验收，不是下一次调用。</p></header>
<input type="checkbox" id="actual"><nav aria-label="图册目录"><div>{''.join(links)}</div>
<label for="actual">原图尺寸</label></nav>
<main>{''.join(sections)}</main></body></html>'''
