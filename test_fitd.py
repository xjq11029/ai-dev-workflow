"""Offline tests for the toolkit, not the fictional Vue or Express product."""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import fitd
import fitd_views

ROOT = Path(__file__).resolve().parent


def run(*args, cwd=ROOT):
    return subprocess.run([sys.executable, '-B', '-X', 'utf8', str(ROOT/'fitd.py'), *args],
                          cwd=cwd, capture_output=True, encoding='utf-8')


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.spec = fitd.read(ROOT/'example.json')
        self.f = self.spec['features']['F-003']
        self.plan = fitd.read(ROOT/'plan.json')
        self.report = fitd.read(ROOT/'review.json')

    def test_both_examples(self):
        for name in ('template.json','example.json'):
            fitd.validate(fitd.read(ROOT/name))

    def test_duplicate_keys(self):
        with self.assertRaises(fitd.Invalid):
            json.loads('{"x":1,"x":2}', object_pairs_hook=fitd.unique)

    def test_module_reference(self):
        self.f['steps'][0]['ref'] = 'missing.click'
        with self.assertRaises(fitd.Invalid):
            fitd.validate(self.spec)

    def test_orphan_module(self):
        self.spec['modules']['extra'] = {'path':'web/extra.ts','role':'未被使用'}
        with self.assertRaises(fitd.Invalid):
            fitd.validate(self.spec)

    def test_http_dispatch_pair(self):
        self.f['steps'][5]['via'] = 'call'
        with self.assertRaises(fitd.Invalid):
            fitd.validate(self.spec)

    def test_duplicate_binding(self):
        self.f['steps'][4]['signature'] = 'GET /api/tasks'
        with self.assertRaises(fitd.Invalid):
            fitd.validate(self.spec)

    def test_shared_function_disagrees(self):
        self.f['steps'][1]['ref'] = 'page.onCreate'
        with self.assertRaises(fitd.Invalid):
            fitd.validate(self.spec)

    def test_invalid_paths(self):
        for path in ('x:/invalid','~/../x','../','/src/a','a\\b','a//b','a/./b','.git/config','src/*.js'):
            with self.subTest(path=path), self.assertRaises(fitd.Invalid):
                fitd.path_name(path)

    def test_negative_case_required(self):
        for case in self.f['checks'].values():
            case['kind'] = 'positive'
        with self.assertRaises(fitd.Invalid):
            fitd.validate(self.spec)

    def test_reverse_lookup(self):
        self.assertEqual(len(fitd.lookup(self.spec,'state').splitlines()),4)
        self.assertIn('repo.updateOwned',fitd.lookup(self.spec,'F-003'))
        self.assertIn('F-003',fitd.lookup(self.spec,'PATCH /api/tasks/:id'))
        self.assertIn('F-002',fitd.lookup(self.spec,'web/TaskForm.vue'))
        with self.assertRaises(fitd.Invalid):
            fitd.lookup(self.spec,'state.scheduleReminder')

    def test_draft_does_not_claim_success(self):
        draft = fitd.draft(self.spec,'F-003')
        self.assertEqual(draft['files'],[])
        self.assertTrue(fitd.audit(self.spec,draft,plan=True))
        self.assertTrue(fitd.audit(self.spec,draft))

    def test_plan_and_report(self):
        self.assertFalse(fitd.audit(self.spec,self.plan,True))
        self.assertFalse(fitd.audit(self.spec,self.report))
        self.assertFalse(fitd.baseline_issues(self.report,self.plan))
        self.assertTrue(fitd.audit(self.spec,self.report,True))

    def test_extra_scope_and_missing_test(self):
        bad = fitd.read(ROOT/'overreach.json')
        result = '\n'.join(fitd.audit(self.spec,bad,True))
        for needle in ('remindAt','scheduleReminder','/remind','T-003-02'):
            self.assertIn(needle,result)

    def test_scope_is_per_feature_not_per_repository(self):
        self.report['files'].append('web/TaskForm.vue')
        self.report['http'].append('POST /api/tasks')
        self.report['dependencies'].append('queue')
        self.assertEqual(len(fitd.audit(self.spec,self.report)),3)

    def test_unlisted_change_to_reused_function(self):
        self.report['symbols']['page.onSetCompleted'] = 'edit'
        self.assertTrue(fitd.audit(self.spec,self.report))
        self.report['files'].append('web/TaskPage.vue')
        self.assertFalse(fitd.audit(self.spec,self.report))
        self.assertTrue(fitd.baseline_issues(self.report,self.plan))

    def test_unknown_manifest_field(self):
        self.report['routes'] = []
        with self.assertRaises(fitd.Invalid):
            fitd.audit(self.spec,self.report)

    def test_no_duplicate_paths(self):
        self.report['files'] *= 2
        with self.assertRaises(fitd.Invalid):
            fitd.audit(self.spec,self.report)

    def test_images_match_contract(self):
        for name, text in [('matrix',fitd_views.matrix(self.spec)),('completion',fitd_views.draw(self.spec,'F-003',self.f))]:
            self.assertEqual((ROOT/(name+'.svg')).read_text(encoding='utf-8').rstrip(),text)
            self.assertEqual(ET.fromstring(text).tag,'{http://www.w3.org/2000/svg}svg')

    def test_views_escape_external_input(self):
        spec = copy.deepcopy(self.spec)
        spec['features']['F-003']['goal'] = '<script> & "é"'
        for text in (fitd_views.matrix(spec),fitd_views.draw(spec,'F-003',spec['features']['F-003'])):
            ET.fromstring(text)
            self.assertNotIn('<script>', text)
            self.assertIn('&lt;script&gt;',text)

    def test_cli_codes(self):
        for args,code in [(('check','example.json'),0), (('audit','example.json','overreach.json','--plan'),1),
                          (('find','example.json','F-999'),2), (('audit','example.json','review.json','--baseline','plan.json'),0)]:
            result = run(*args)
            self.assertEqual(result.returncode,code,result.stderr)

    def test_never_overwrite_an_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'draft.json'
            args = ('draft','example.json','F-003','-o',str(out))
            self.assertEqual(run(*args).returncode,0)
            original = out.read_bytes()
            self.assertEqual(run(*args).returncode,2)
            self.assertEqual(out.read_bytes(),original)

    @unittest.skipUnless(shutil.which('git'),'Git not installed')
    def test_index_compared_to_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            def git(*args):
                subprocess.run(['git',*args],cwd=tmp,check=True,capture_output=True)
            git('init','--quiet')
            args = ('audit', str(ROOT/'example.json'), str(ROOT/'review.json'), '--staged')
            self.assertEqual(run(*args,cwd=tmp).returncode,1)
            for name in self.report['files']:
                path = Path(tmp)/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text('fixture',encoding='utf-8')
            git('add','-f','--',*self.report['files'])
            result = run(*args,cwd=tmp)
            self.assertEqual(result.returncode,0,result.stderr)
            extra = 'web/额外 文件.ts'
            (Path(tmp)/extra).write_text('extra',encoding='utf-8')
            git('add','-f','--',extra)
            result = run(*args,cwd=tmp)
            self.assertEqual(result.returncode,1,result.stderr)
            self.assertIn(extra,result.stderr)


if __name__ == '__main__':
    unittest.main()
