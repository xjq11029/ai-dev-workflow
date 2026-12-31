"""FITD Kit: validate feature contracts, draw maps and compare change manifests."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


class Invalid(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Invalid(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f'JSON 键重复：{key}')
        result[key] = value
    return result


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'), object_pairs_hook=unique)


def obj(value, at, keys=None):
    need(isinstance(value, dict) and value, f'{at} 应为非空对象')
    if keys is not None:
        delta = sorted(set(value) ^ set(keys.split()))
        need(not delta, f'{at} 缺少或多出字段：{", ".join(delta)}')


def text(value, at):
    need(isinstance(value, str) and value and value.strip() == value and value.isprintable(),
         f'{at} 应为无首尾空格的单行非空文本')


def strings(values, at, required=False):
    need(isinstance(values, list) and (not required or values), f'{at} 应为列表（检查是否为空）')
    for value in values:
        text(value, at)
    need(len(values) == len(set(values)), f'{at} 不得重复')


def path_name(value):
    text(value, 'path')
    parts = value.split('/')
    need(not re.search(r'[\\:*?"<>|]', value) and all(
        part not in ('', '.', '..') and part.lower() != '.git' and not part.endswith((' ', '.'))
        for part in parts), f'需要精确的仓库相对路径：{value}')


def module_of(step):
    return step['ref'].split('.')[0]


def endpoint(step):
    return step['signature'] if step['via'] == 'http' else None


def validate(spec):
    obj(spec, '契约', 'version title out_of_scope modules features')
    need(type(spec['version']) is int and spec['version'] == 1, '只支持 version: 1')
    text(spec['title'], 'title')
    strings(spec['out_of_scope'], 'out_of_scope', True)
    modules = spec['modules']
    obj(modules, 'modules')
    obj(spec['features'], 'features')
    used, tests, files, test_files = set(), set(), set(), set()
    symbols, routes = {}, {}
    for name, item in modules.items():
        need(re.fullmatch(r'[a-zA-Z][\w-]*', name), f'无效模块 ID：{name}')
        obj(item, name, 'path role')
        text(item['role'], name + '.role')
        path_name(item['path'])
        key = item['path'].casefold()
        need(key not in files, f'重复的模块路径：{item["path"]}')
        files.add(key)
    for fid, f in spec['features'].items():
        need(re.fullmatch(r'F-[0-9]{3,}', fid), f'功能编号格式不正确：{fid}')
        obj(f, fid, 'goal precondition steps reads writes dependencies success failures checks')
        for key in ('goal', 'precondition', 'success'):
            text(f[key], f'{fid}.{key}')
        for key in ('reads', 'writes', 'dependencies', 'failures'):
            strings(f[key], f'{fid}.{key}', key == 'failures')
        steps = f['steps']
        need(isinstance(steps, list) and steps, f'{fid} 缺少调用链')
        seen = set()
        for i, step in enumerate(steps):
            at = f'{fid}.steps[{i}]'
            obj(step, at, 'via ref signature duty')
            for key in step:
                text(step[key], f'{at}.{key}')
            via, ref, sig = step['via'], step['ref'], step['signature']
            need(via in ('entry', 'call', 'emit', 'http', 'dispatch'), f'{at} 未知关系：{via}')
            need((i == 0) == (via == 'entry'), f'{at} 只有第一步应为 entry')
            name, sep, member = ref.partition('.')
            need(name in modules and sep and re.fullmatch(r'[\w$-]+', member), f'{at} 未知模块或无效符号：{ref}')
            need(ref not in seen, f'{fid} 主路径内符号重复：{ref}')
            seen.add(ref)
            used.add(name)
            need((via == 'dispatch') == (i > 0 and steps[i-1]['via'] == 'http'),
                 f'{at} http 后须紧跟 dispatch，dispatch 只能跟在 http 后')
            if via == 'http':
                need(i + 1 < len(steps) and re.fullmatch(r'[A-Z]+ /[^\s?#]*', sig), f'{at} 无效 HTTP 绑定')
                need(routes.setdefault(sig, ref) == ref, f'{sig} 绑定冲突')
            else:
                need(sig.startswith('(') and ')' in sig, f'{at} 函数签名应从参数列表开始')
            identity = (via == 'http', sig, step['duty'])
            need(symbols.setdefault(ref, identity) == identity, f'共享符号的签名或职责冲突：{ref}')
        kinds = set()
        obj(f['checks'], fid + '.checks')
        for tid, case in f['checks'].items():
            need(re.fullmatch(r'T-[0-9]{3,}-[0-9]{2,}', tid) and tid not in tests,
                 f'验收编号重复或无效：{tid}')
            tests.add(tid)
            obj(case, tid, 'kind path given when then')
            for key in case:
                text(case[key], f'{tid}.{key}')
            path_name(case['path'])
            test_files.add(case['path'].casefold())
            kinds.add(case['kind'])
        need(kinds == {'positive', 'negative'}, f'{fid} 必须同时有 positive 和 negative 验收')
    need(not files & test_files, '测试与实现不能共用路径')
    need(used == set(modules), '未被功能引用的模块：' + ', '.join(sorted(set(modules) - used)))


def feature(spec, fid):
    need(isinstance(fid, str) and fid in spec['features'], f'未知功能：{fid}')
    return spec['features'][fid]


def draft(spec, fid):
    f = feature(spec, fid)
    return dict(feature=fid, files=[], symbols={s['ref']: 'reuse' for s in f['steps']},
                http=[endpoint(s) for s in f['steps'] if endpoint(s)], reads=f['reads'].copy(),
                writes=f['writes'].copy(), dependencies=f['dependencies'].copy(),
                tests=dict.fromkeys(f['checks'], 'todo'))


def compare(actual, allowed, label, exact=True):
    extra, missing = set(actual) - set(allowed), set(allowed) - set(actual)
    issues = []
    if extra:
        issues.append(f'{label} 越界：' + ', '.join(sorted(extra)))
    if exact and missing:
        issues.append(f'{label} 缺失：' + ', '.join(sorted(missing)))
    return issues


def audit(spec, change, plan=False):
    obj(change, '清单', 'feature files symbols http reads writes dependencies tests')
    fid = change['feature']
    f = feature(spec, fid)
    expected = draft(spec, fid)
    issues = []
    for key in ('files', 'http', 'reads', 'writes', 'dependencies'):
        strings(change[key], key)
        if key != 'files':
            issues += compare(change[key], expected[key], key)
    modules = spec['modules']
    paths = {s['ref']: modules[module_of(s)]['path'] for s in f['steps']}
    files = set(change['files'])
    if not files:
        issues.append('files 为空：草案尚未列出实际变更')
    for path in files:
        path_name(path)
    test_paths = {case['path'] for case in f['checks'].values()}
    issues += compare(files, set(paths.values()) | test_paths, 'files', False)
    for key in ('symbols', 'tests'):
        obj(change[key], key)
        issues += compare(change[key], expected[key], key)
    touched = set()
    for ref, action in change['symbols'].items():
        need(action in ('add', 'edit', 'reuse'), f'{ref} 只接受 add / edit / reuse')
        if action != 'reuse' and ref in paths:
            touched.add(paths[ref])
    issues += compare(files & set(paths.values()), touched, '文件与新增/修改符号对应关系')
    status = 'todo' if plan else 'pass'
    for tid, value in change['tests'].items():
        if value != status:
            issues.append(f'{tid} 期望 {status}，实际 {value}')
    return issues


def baseline_issues(change, old):
    issues = []
    for key in ('feature', 'symbols', 'http', 'reads', 'writes', 'dependencies', 'files'):
        a, b = change[key], old[key]
        if isinstance(a, list):
            issues += compare(a, b, '相对已确认计划 ' + key)
        elif a != b:
            issues.append('偏离已确认计划：' + key)
    return issues


def staged_paths():
    # Run at the consumer repository root. A rename is both a deletion and an addition.
    def git(*args):
        return subprocess.run(['git', *args], capture_output=True, check=True).stdout
    need(not git('rev-parse', '--show-prefix').strip(), '--staged 请在目标仓库根目录运行')
    data = git('diff', '--cached', '--name-only', '--no-renames', '--no-ext-diff', '-z', '--')
    return {p.decode('utf-8') for p in data.split(b'\0') if p}


def lookup(spec, key):
    hits = []
    for fid, f in spec['features'].items():
        for i, s in enumerate(f['steps'], 1):
            mod = module_of(s)
            path = spec['modules'][mod]['path']
            if key in (fid, mod, s['ref'], path, endpoint(s)):
                hits.append(f'{fid} {f["goal"]} · {i:02} · {path} · {s["ref"]} {s["signature"]} · {s["duty"]}')
    need(hits, f'未登记：{key}')
    return '\n'.join(hits)


def output(content, args):
    if not args.output:
        print(content)
        return
    with Path(args.output).open('x', encoding='utf-8', newline='\n') as fh:
        fh.write(content.rstrip('\n') + '\n')
    print('已写入：' + args.output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for cmd, help_text in [('check','检查契约'), ('find','按功能、模块、文件、符号或接口反查'),
                           ('draft','生成待编辑的变更计划'), ('audit','核对计划或交付清单'),
                           ('draw','绘制单功能调用链'), ('matrix','绘制模块与功能矩阵')]:
        p = sub.add_parser(cmd, help=help_text)
        p.add_argument('contract')
        if cmd in ('draft','draw'):
            p.add_argument('feature')
        if cmd in ('draft','draw','matrix'):
            p.add_argument('-o', '--output', help='仅新建，不覆盖已有文件')
        if cmd == 'find':
            p.add_argument('key')
        if cmd == 'audit':
            p.add_argument('manifest')
            group = p.add_mutually_exclusive_group()
            group.add_argument('--plan', action='store_true', help='只看计划，验收状态必须为 todo')
            group.add_argument('--baseline', help='额外比对已确认的计划')
            p.add_argument('--staged', action='store_true', help='比对当前项目的 Git 暂存文件清单')
    args = parser.parse_args()
    spec = read(args.contract)
    validate(spec)
    if args.command == 'check':
        features = list(spec['features'].values())
        print(f"契约结构通过：{len(features)} 个功能，{len(spec['modules'])} 个模块，"
              f"{sum(len(f['checks']) for f in features)} 条验收条件。未运行产品测试。")
    elif args.command == 'find':
        print(lookup(spec, args.key))
    elif args.command == 'draft':
        output(json.dumps(draft(spec, args.feature), ensure_ascii=False, indent=2), args)
    elif args.command in ('matrix', 'draw'):
        import fitd_views
        if args.command == 'matrix':
            output(fitd_views.matrix(spec), args)
        else:
            output(fitd_views.draw(spec, args.feature, feature(spec, args.feature)), args)
    else:
        change = read(args.manifest)
        issues = audit(spec, change, args.plan)
        if args.baseline:
            old = read(args.baseline)
            issues += ['基线：' + issue for issue in audit(spec, old, True)]
            issues += baseline_issues(change, old)
        if args.staged:
            paths = staged_paths()
            if not paths:
                issues.append('暂存区无变更，无法验收')
            issues += compare(paths, change['files'], 'Git 暂存区')
        if issues:
            print('\n'.join('拒绝 · ' + issue for issue in issues), file=sys.stderr)
            return 1
        mode = '计划' if args.plan else '交付清单'
        print(f"{change['feature']} {mode}一致。" + ('已核对暂存路径。' if args.staged else '未核对 Git。')
              + '未解析源码，未执行或证明产品测试。')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.CalledProcessError, RecursionError) as exc:
        print(f'输入或环境错误：{exc}', file=sys.stderr)
        raise SystemExit(2)
