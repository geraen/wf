import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import os
import shutil
import re

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import wf_tracker as tracker


class FakeAPI:
    def __init__(self):
        self.issues = []
        self.comments = {}
        self.events = {}
        self.mutations = []
        self.labels = set()
        self.fail = False
        self.created_then_timeout = False

    def request(self, method, path, data=None):
        import copy
        if self.fail:
            raise tracker.Blocked('network unavailable')
        if method!='GET':self.mutations.append((method,path,data))
        tail = path.split('/repos/owner/repo/')[-1]
        if tail.startswith('issues?'):
            from urllib.parse import parse_qs
            page = int(parse_qs(tail.split('?')[1]).get('page', ['1'])[0])
            return copy.deepcopy(self.issues[(page-1)*100:page*100])
        if tail == 'labels' and method == 'POST':
            self.labels.add(data['name'])
            return data
        if tail.startswith('labels/'):
            if tail.split('/')[-1] not in self.labels:
                raise tracker.APIError(404)
            return {}
        if tail == 'issues' and method == 'POST':
            issue = dict(number=len(self.issues)+1, title=data['title'], body=data['body'], labels=[{'name':v} for v in data.get('labels',[])], state='open', state_reason=None, html_url='https://github.com/owner/repo/issues/'+str(len(self.issues)+1))
            self.issues.append(issue)
            if self.created_then_timeout:
                self.created_then_timeout=False
                raise tracker.Blocked('timeout')
            return copy.deepcopy(issue)
        parts=tail.split('?')[0].split('/')
        n=int(parts[1])
        issue=next(v for v in self.issues if v['number']==n)
        if len(parts)==2:
            if method=='PATCH': issue.update(data)
            return copy.deepcopy(issue)
        if parts[2]=='labels':
            if method=='POST':
                current={v['name'] for v in issue['labels']}
                issue['labels']=[{'name':v} for v in current|set(data['labels'])]
            elif method=='DELETE': issue['labels']=[v for v in issue['labels'] if v['name']!=__import__('urllib.parse',fromlist=['unquote']).unquote(parts[3])]
            return copy.deepcopy(issue['labels'])
        if parts[2]=='events':return copy.deepcopy(self.events.get(n,[]))
        if parts[2]=='comments':
            if method=='POST': self.comments.setdefault(n,[]).append({'body':data['body']})
            return copy.deepcopy(self.comments.get(n,[]))
        raise AssertionError((method,path,data))


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()/'repo'
        self.root.mkdir()
        self.git('init','-b','main')
        self.git('config','user.name','Test')
        self.git('config','user.email','test@example.test')
        (self.root/'initial').write_text('base')
        self.git('add','initial')
        self.git('commit','-m','base')
        self.git('remote','add','origin','https://github.com/owner/repo.git')
        self.api=FakeAPI()
        self.t=tracker.Tracker(self.root,api=self.api)

    def git(self,*args):
        return subprocess.check_output(['git','-C',str(self.root),*args],text=True,stderr=subprocess.DEVNULL).strip()

    def create(self,title='Task',depends=None):
        body=tracker.task_body('Description',{'slug':'task','depends':depends or [],'source':'user','date':'2026-11-17','context':'Context'})
        return self.t.create(title,body,'test-'+title)

    def test_read_is_paginated_and_does_not_create_control_files(self):
        for i in range(101): self.create(str(i))
        self.api.issues.append({'number':999,'pull_request':{},'labels':[{'name':'wf'}]})
        self.assertEqual(len(self.t.list()),101)
        for child in (self.root/'.git/wf-tracker').iterdir():
            pass
        import shutil
        shutil.rmtree(self.root/'.git/wf-tracker')
        self.assertEqual(len(self.t.list()),101)
        self.assertFalse((self.root/'.git/wf-tracker').exists())

    def test_list_fetches_generations_concurrently_and_preserves_order(self):
        from threading import Barrier
        self.create('first')
        self.create('second')
        barrier = Barrier(2, timeout=3)
        def generation(number):
            barrier.wait()
            return number * 10
        with patch.object(self.t, 'generation', side_effect=generation):
            result = self.t.list()
        self.assertEqual([(v['number'], v['generation']) for v in result], [(1, 10), (2, 20)])

    def test_overview_is_paginated_without_generation_or_fingerprints(self):
        body = tracker.task_body('Requirements', {'slug': 'task', 'depends': []})
        self.api.issues = [
            dict(number=i, title=f'Task {i}', body=body, labels=['wf'],
                 state='closed' if i == 109 else 'open',
                 state_reason='completed' if i == 109 else None)
            for i in range(1, 110)
        ]
        self.api.issues[1]['labels'].append(tracker.PAUSED)
        self.api.issues[2]['labels'].append(tracker.AWAITING_PUSH)
        self.api.events[2] = [{'event': 'reopened', 'id': 42}]
        self.api.issues.append(dict(number=999, pull_request={}, labels=['wf']))
        with patch.object(self.api, 'request', wraps=self.api.request) as request:
            overview = self.t.list(overview=True)
        self.assertEqual(request.call_count, 2)
        self.assertTrue(all('/issues?' in c.args[1] for c in request.call_args_list))
        self.assertEqual(len(overview), 109)
        self.assertEqual(overview[1]['labels'], ['wf', tracker.PAUSED])
        self.assertEqual(overview[2]['labels'], ['wf', tracker.AWAITING_PUSH])
        self.assertEqual(overview[-1]['state_reason'], 'completed')
        self.assertTrue(all('fingerprint' not in v and 'generation' not in v for v in overview))
        self.assertFalse((self.root/'.git/wf-tracker').exists())
        self.assertEqual(self.api.mutations, [])
        full = self.t.get(2)
        self.assertEqual(full['generation'], 42)
        self.assertTrue(full['fingerprint'])
        with self.assertRaises(tracker.Blocked):
            self.t.start(2, overview[1].get('fingerprint'))
        self.assertEqual(self.api.mutations, [])

    def test_overview_fails_closed_on_malformed_metadata_or_failed_listing(self):
        self.api.issues.append(dict(number=1, title='Task', body='bad', labels=['wf'],
                                    state='open'))
        with self.assertRaises(tracker.Blocked):
            self.t.list(overview=True)
        self.api.fail = True
        with self.assertRaises(tracker.Blocked):
            self.t.list(overview=True)
        self.assertEqual(self.api.mutations, [])

    def test_overview_cli_option_is_explicit_and_local_list_unchanged(self):
        self.assertTrue(tracker.parser().parse_args(['--project', str(self.root), 'list', '--overview']).overview)
        self.assertFalse(tracker.parser().parse_args(['--project', str(self.root), 'list']).overview)
        self.git('remote', 'remove', 'origin')
        local = tracker.Tracker(self.root, api=self.api)
        self.assertEqual(local.list(overview=True), local.list())

    def test_credential_helper_failure_does_not_expose_stderr(self):
        result = subprocess.CompletedProcess([], 128, '', 'failed to get: -50\nsecret-value')
        with patch.dict(os.environ, {}, clear=True), patch.object(tracker.subprocess, 'run', return_value=result):
            with self.assertRaises(tracker.Blocked) as error:
                tracker.GitHubAPI().request('GET', '/repos/owner/repo/issues')
        self.assertIn('Keychain', str(error.exception))
        self.assertNotIn('secret-value', str(error.exception))

    def test_uncertain_create_recovers_without_duplicate(self):
        self.api.created_then_timeout=True
        with self.assertRaises(tracker.Blocked): self.create()
        self.assertEqual(self.create()['number'],1)
        self.assertEqual(len(self.api.issues),1)

    def test_stale_start_preserves_body_and_user_labels(self):
        issue=self.create()
        self.api.issues[0]['labels'].append({'name':'personal'})
        self.t.start(1,issue['fingerprint'])
        self.assertIn('personal',[v['name'] for v in self.api.issues[0]['labels']])
        self.assertEqual(self.api.issues[0]['body'],issue['body'])
        self.api.issues[0]['title']='Human change'
        with self.assertRaises(tracker.Blocked): self.t.start(1,issue['fingerprint'])

    def test_not_planned_dependency_blocks(self):
        self.create('first')
        second=self.create('second',['issue:1'])
        self.api.issues[0].update(state='closed',state_reason='not_planned')
        with self.assertRaises(tracker.Blocked): self.t.start(2,second['fingerprint'])
        self.api.issues[0]['state_reason']='completed'
        self.t.start(2,second['fingerprint'])

    def test_refresh_paginates_without_issue_history(self):
        body = tracker.task_body('Requirements', {'slug': 'task', 'depends': ['issue:1']})
        self.api.issues = [
            dict(number=i, title=f'Task {i}', body=body, labels=['wf'],
                 state='closed' if i == 120 else 'open')
            for i in range(1, 121)
        ]
        self.api.issues[1]['labels'].append(tracker.PAUSED)
        self.api.events[2] = [{'event': 'reopened', 'id': 42}]
        self.t.view.parent.mkdir()
        self.t.view.write_text(tracker.MARKER + '\n## Done\n\n| old closed row |\n')
        with patch.object(self.api, 'request', wraps=self.api.request) as request:
            result = self.t.refresh()
        self.assertEqual((result['open'], result['closed']), (119, 1))
        self.assertEqual(
            [call.args[1].split('/repos/owner/repo/', 1)[1] for call in request.call_args_list],
            [f'issues?state=all&per_page=100&page={page}' for page in (1, 2)],
        )
        overview = self.t.view.read_text()
        self.assertIn('## Open\n', overview)
        self.assertEqual(sum(line.startswith('| [#') for line in overview.splitlines()), 119)
        self.assertIn('| paused | Task 2 |', overview)
        self.assertNotIn('## Done', overview)
        self.assertNotIn('old closed row', overview)
        self.assertNotIn('[#120]', overview)

    def test_refresh_preserves_file_on_network_failure(self):
        self.create()
        self.t.refresh()
        path=self.root/'docs/BACKLOG.md'
        original=path.read_bytes()
        self.api.fail=True
        with self.assertRaises(tracker.Blocked): self.t.refresh()
        self.assertEqual(path.read_bytes(),original)
        self.assertIn(b'<!-- wf-github-overview: 1 -->',original)

    def test_non_generated_backlog_is_not_overwritten(self):
        (self.root/'docs').mkdir()
        (self.root/'docs/BACKLOG.md').write_text('My notes')
        with self.assertRaises(tracker.Blocked): self.t.refresh()
        self.assertEqual((self.root/'docs/BACKLOG.md').read_text(),'My notes')

    def test_migration_maps_open_and_legacy_dependencies_and_is_repeatable(self):
        (self.root/'docs').mkdir()
        p=self.root/'docs/BACKLOG.md'
        p.write_text('## Open\n\n| # | Stage | Описание | Приоритет | Depends | Source | Context | Suggested next step | Добавлено | Slug |\n|---|---|---|---|---|---|---|---|---|---|\n| 9 | — | Dependent | P1 | #8, old | user | Needs #8 | `$wf #9` | 2026-11-17 | dependent |\n| 8 | — | Foundation | P2 | — | user | — | `$wf #8` | 2026-11-17 | foundation |\n\n## Done\n\n| # | Описание | Slug | Date | Directory |\n|---|---|---|---|---|\n| 3 | Old | old | 2026-11-01 | old |\n')
        self.git('add','docs/BACKLOG.md');self.git('commit','-m','backlog')
        result=self.t.migrate()
        self.assertEqual(result['mapping'],{'9':1,'8':2})
        self.assertEqual(self.t.get(1)['metadata']['depends'],['issue:2','legacy:3'])
        self.assertIn('3',self.t.config['migration']['legacy_done'])
        self.assertEqual(self.t.migrate()['mapping'],result['mapping'])
        self.assertEqual(len(self.api.issues),2)
        self.assertNotIn('| 3 |',p.read_text())

    def remote_transport(self,remote):
        directory=self.root.parent/'git-transport'
        directory.mkdir(exist_ok=True)
        executable=directory/'git'
        executable.write_text('#!'+sys.executable+'\nimport os,sys\n'+'args=['+repr(str(remote))+' if arg == "https://github.com/owner/repo.git" else arg for arg in sys.argv[1:]]\n'+'os.execv('+repr(shutil.which('git'))+',['+repr(shutil.which('git'))+']+args)\n')
        executable.chmod(0o755)
        return {'PATH':str(directory)+os.pathsep+os.environ['PATH']}

    def publication_batch(self):
        # Local equivalents of RelizoR develop, submitted for #74 at the tip.
        self.git('checkout', '-b', 'develop')
        remote = self.root.parent / 'remote.git'
        self.git('clone', '--bare', str(self.root), str(remote))
        control = self.root / '.git/wf'
        control.mkdir()
        (control / 'guard').touch()
        tasks = {}
        for number, sha in [(73, 'f2bf0f4'), (75, '7e8bab2'), (74, '0c47801')]:
            self.create(sha)
            self.api.issues[-1]['number'] = number
            self.git('commit', '--allow-empty', '-m', sha)
            commit = self.git('rev-parse', 'HEAD')
            key = f'T{number}_delivery'
            tasks[key] = dict(tracker=dict(backend='github', repository='owner/repo', number=number),
                              lifecycle='closed', result_commit=commit, target='develop')
            (control / 'state.json').write_text(json.dumps(dict(hub=str(self.root), tasks=tasks, owners={})))
            self.t.awaiting_push(number, self.t.get(number)['fingerprint'], commit, 'develop', task=key)
        self.git('push', str(remote), 'develop')
        self.api.mutations.clear()
        self.transport = self.remote_transport(remote)
        self.expected = self.t.get(74)['fingerprint']

    def reconcile_cli(self, status=0, target='develop'):
        import io
        argv = ['wf_tracker.py', '--project', str(self.root), 'reconcile', '--target', target,
                '--number', '74', '--expected', self.expected]
        with patch.dict(os.environ, self.transport), patch.object(tracker, 'GitHubAPI', return_value=self.api), \
                patch.object(sys, 'argv', argv), patch('sys.stdout', new_callable=io.StringIO) as out:
            self.assertEqual(tracker.main(), status, out.getvalue())
            return json.loads(out.getvalue())

    def test_relizor_batch_submit_74(self):
        self.publication_batch()
        result = self.reconcile_cli()
        self.assertCountEqual(result['completed'], [73, 75, 74])
        for n in (73, 75, 74):
            issue = self.t.get(n)
            self.assertEqual((issue['state'], issue['state_reason']), ('closed', 'completed'))
            self.assertNotIn(tracker.AWAITING_PUSH, tracker.label_names(issue))
        overview = self.t.view.read_text()
        self.assertIn('## Open\n', overview)
        self.assertNotIn('## Done', overview)
        self.assertNotIn('| [#', overview)
        self.assertEqual(result['overview']['closed'], 3)
        self.api.mutations.clear()
        self.reconcile_cli()
        self.assertFalse(self.api.mutations)

    def test_batch_isolates_deeply_nested_result_comment(self):
        self.publication_batch()
        nested = '[' * 2000 + ']' * 2000
        self.api.comments[73].append({'body': '```wf-result\n' + nested + '\n```'})
        foreign = dict(repository='owner/repo', number=75, target='other')
        self.api.comments[75].append({'body': '```wf-result\n' + json.dumps(foreign) + '\n```'})
        result = self.reconcile_cli(2)
        self.assertIn('75', result['blocked'])
        self.assertIn('73', result['blocked'])
        self.assertEqual(self.t.get(73)['state'], 'open')
        self.assertEqual(result['completed'], [74])
        self.assertEqual(result['overview']['closed'], 1)

    def test_batch_retry_after_one_missing_receipt(self):
        self.publication_batch()
        receipt = next(p for p in self.t.operations.glob('result-*.json') if json.loads(p.read_text())['number']==73)
        data = receipt.read_bytes()
        receipt.unlink()
        result = self.reconcile_cli(2)
        self.assertIn('provenance', result['blocked']['73'])
        self.assertEqual(self.t.get(73)['state'], 'open')
        self.assertCountEqual(result['completed'], [74, 75])
        self.assertEqual(self.t.view.read_text().count('| awaiting-push |'), 1)
        receipt.write_bytes(data)
        self.assertEqual(self.reconcile_cli()['completed'], [73])

    def test_batch_isolates_drift_reopen_and_overview_failure(self):
        self.publication_batch()
        self.api.issues[0]['title'] = 'Revised requirements'
        self.api.events[75] = [{'event': 'reopened', 'id': 99}]
        self.api.issues.append(dict(number=76, labels=['wf'], body='malformed metadata', state='open'))
        result = self.reconcile_cli(2)
        self.assertIn('overview_error', result)
        self.assertIn('requirements', result['blocked']['73'])
        self.assertIn('generation', result['blocked']['75'])
        self.assertEqual(result['completed'], [74])
        self.assertEqual([self.t.get(n)['state'] for n in (73, 75)], ['open', 'open'])

    def test_batch_does_not_cross_target_or_trust_local_tip(self):
        self.publication_batch()
        result = self.reconcile_cli(2, target='main')
        self.assertCountEqual(result['skipped'], [73, 75])
        self.assertIn('different target', result['blocked']['74'])
        self.assertFalse(self.api.mutations)
        self.git('commit', '--allow-empty', '-m', 'unpublished')
        state = self.root / '.git/wf/state.json'
        registry = json.loads(state.read_text())
        registry['tasks']['T73_delivery']['result_commit'] = self.git('rev-parse', 'HEAD')
        del registry['tasks']['T75_delivery']
        state.write_text(json.dumps(registry))
        self.t.awaiting_push(73, self.t.get(73)['fingerprint'], self.git('rev-parse', 'HEAD'),
                             'develop', task='T73_delivery')
        result = self.reconcile_cli(2)
        self.assertIn('not in the remote target', result['blocked']['73'])
        self.assertIn('registered publication run', result['blocked']['75'])
        self.assertEqual(result['completed'], [74])

    def test_publication_strips_hostile_git_selectors_and_preserves_source(self):
        issue=self.create()
        remote=self.root.parent/'remote.git'
        subprocess.run(['git','clone','--bare',str(self.root),str(remote)],check=True,capture_output=True)
        commit=self.git('rev-parse','HEAD')
        self.t.awaiting_push(1,issue['fingerprint'],commit,'main')
        refs=self.git('show-ref')
        index=(self.root/'.git/index').read_bytes()
        config=(self.root/'.git/config').read_bytes()
        hostile={**self.remote_transport(remote),'GIT_DIR':str(self.root/'.git'),'GIT_WORK_TREE':str(self.root),'GIT_COMMON_DIR':str(self.root/'.git'),'GIT_INDEX_FILE':str(self.root.parent/'poison-index')}
        with patch.dict(os.environ,hostile):
            self.assertEqual(self.t.complete(1,issue['fingerprint'])['state'],'closed')
        self.assertEqual(self.git('show-ref'),refs)
        self.assertEqual((self.root/'.git/index').read_bytes(),index)
        self.assertEqual((self.root/'.git/config').read_bytes(),config)
        self.assertFalse((self.root.parent/'poison-index').exists())

    def test_current_issue_uses_one_commit_and_waits_for_remote_publication(self):
        import json
        issue = self.create()
        self.git('add', '.wf-tracker.json')
        self.git('commit', '-m', 'Bind tracker')
        before = self.git('worktree', 'list', '--porcelain')
        remote = self.root.parent / 'remote.git'
        subprocess.run(['git', 'clone', '--bare', str(self.root), str(remote)], check=True, capture_output=True)
        ws = Path(tracker.workspace.__file__)

        def cli(command, *args):
            return json.loads(subprocess.check_output(
                [sys.executable, str(ws), command, *args, '--hub', str(self.root)], text=True))

        task = ('--task', 'T1_text', '--owner', 'owner')
        cli('init', '--target', 'main')
        cli('start', '--target', 'main', *task, '--in-place', '--path', 'initial',
            '--issue-repository', 'owner/repo', '--issue-number', '1')
        with patch.dict(os.environ, {'WF_OWNER_TOKEN': 'owner'}):
            self.t.start(1, issue['fingerprint'])
        (self.root / 'initial').write_text('checked')
        candidate = cli('current', 'candidate', *task)
        result = cli('current', 'publish', *task, '--tree', candidate['tree'], '--message', 'Text fix')
        (self.root / '.wf/archive/T1_text').mkdir(parents=True)
        cli('finish', *task, '--commit', result['commit'])
        self.t.awaiting_push(1, issue['fingerprint'], result['commit'], 'main', task='T1_text')
        cli('current', 'release', *task)
        after = self.git('worktree', 'list', '--porcelain')
        self.assertEqual(re.sub(r'^HEAD [a-f0-9]+$', 'HEAD', after, flags=re.M),
                         re.sub(r'^HEAD [a-f0-9]+$', 'HEAD', before, flags=re.M))
        self.assertEqual(self.git('rev-list', '--count', candidate['base'] + '..HEAD'), '1')
        self.assertEqual(self.t.get(1)['state'], 'open')
        self.assertIn('wf:awaiting-push', {label['name'] for label in self.t.get(1)['labels']})
        cli('start', '--target', 'main', '--task', 'L_next', '--owner', 'next', '--in-place', '--path', 'initial')
        with patch.dict(os.environ, self.remote_transport(remote)):
            with self.assertRaisesRegex(tracker.Blocked, 'not in the remote target'):
                self.t.complete(1, issue['fingerprint'])
            self.git('push', str(remote), 'main')
            self.assertEqual(self.t.complete(1, issue['fingerprint'])['state'], 'closed')

    def test_publication_requires_remote_ancestry_and_is_repeatable(self):
        issue=self.create()
        remote=self.root.parent/'remote.git'
        subprocess.run(['git','clone','--bare',str(self.root),str(remote)],check=True,capture_output=True)
        (self.root/'initial').write_text('integrated')
        self.git('add','initial');self.git('commit','-m','result')
        commit=self.git('rev-parse','HEAD')
        self.t.awaiting_push(1,issue['fingerprint'],commit,'main')
        cfg=self.remote_transport(remote)
        with patch.dict(os.environ,cfg):
            with self.assertRaises(tracker.Blocked):self.t.complete(1,issue['fingerprint'])
            self.assertEqual(self.t.get(1)['state'],'open')
            self.git('push',str(remote),'main')
            self.assertEqual(self.t.complete(1,issue['fingerprint'])['state'],'closed')
            self.assertEqual(self.t.complete(1,issue['fingerprint'])['state_reason'],'completed')
        self.assertEqual(self.git('diff','--name-only'),'')

    def test_reopened_issue_delivers_exact_registered_run_and_preserves_history(self):
        import json
        issue=self.create()
        remote=self.root.parent/'remote.git'
        subprocess.run(['git','clone','--bare',str(self.root),str(remote)],check=True,capture_output=True)
        control=self.root/'.git/wf';control.mkdir();(control/'guard').write_text('')
        identity={'backend':'github','repository':'owner/repo','number':1}
        first={'tracker':identity,'lifecycle':'closed','result_commit':self.git('rev-parse','HEAD'),'target':'main'}
        state={'hub':str(self.root),'tasks':{'T1_first':first},'owners':{}}
        registry=control/'state.json'
        registry.write_text(json.dumps(state))
        cfg=self.remote_transport(remote)
        with patch.dict(os.environ,cfg):
            self.t.awaiting_push(1,issue['fingerprint'],first['result_commit'],'main',task='T1_first')
            self.t.complete(1,issue['fingerprint'])
            self.api.issues[0].update(state='open',state_reason='reopened')
            self.api.events.setdefault(1,[]).append({'id':1,'event':'reopened'})
            reopened=self.t.get(1)
            (self.root/'initial').write_text('second delivery')
            self.git('add','initial');self.git('commit','-m','second result')
            second={'tracker':identity,'lifecycle':'closed','result_commit':self.git('rev-parse','HEAD'),'target':'main'}
            state['tasks']['T1_second']=second
            registry.write_text(json.dumps(state))
            with self.assertRaises(tracker.Blocked):
                self.t.awaiting_push(1,reopened['fingerprint'],second['result_commit'],'main',task='T1_first')
            self.t.awaiting_push(1,reopened['fingerprint'],second['result_commit'],'main')
            self.t.awaiting_push(1,reopened['fingerprint'],second['result_commit'],'main',task='T1_second')
            self.git('push',str(remote),'main')
            self.assertEqual(self.t.complete(1,reopened['fingerprint'])['state_reason'],'completed')
        self.assertEqual(json.loads(registry.read_text())['tasks']['T1_first'],first)
        self.assertEqual(len(self.api.comments[1]),2)
        self.assertIn('"task": "T1_second"',self.api.comments[1][-1]['body'])

    def test_invalid_result_does_not_close_issue(self):
        issue=self.create()
        with self.assertRaises(tracker.Blocked):self.t.complete(1,issue['fingerprint'])
        self.assertEqual(self.t.get(1)['state'],'open')

    def test_failed_creation_without_visible_marker_does_not_repost(self):
        self.api.fail=True
        with self.assertRaises(tracker.Blocked):self.create()
        self.api.fail=False
        # Failure happened before the POST journal, so first real creation is safe.
        self.assertEqual(self.create()['number'],1)
        issue=self.create('another')
        self.api.issues.pop()
        with self.assertRaises(tracker.Blocked):self.create('another')
        self.assertEqual(len(self.api.issues),1)

    def test_refresh_rejects_symlink(self):
        outside=self.root.parent/'outside'
        outside.write_text('keep')
        (self.root/'docs').mkdir()
        (self.root/'docs/BACKLOG.md').symlink_to(outside)
        with self.assertRaises(tracker.Blocked):tracker.Tracker(self.root,api=self.api)
        self.assertEqual(outside.read_text(),'keep')

    def test_explicit_adoption_preserves_manual_description_and_labels(self):
        self.api.issues.append({'number':1,'title':'Manual task','body':'Human description','state':'open','state_reason':None,'labels':[{'name':'personal'}]})
        self.assertEqual(self.t.list(),[])
        raw=self.t.get(1,raw=True)
        self.assertIsNone(raw['metadata'])
        issue=self.t.adopt(1,raw['fingerprint'],{'slug':'manual','depends':[]})
        self.assertTrue(issue['body'].startswith('Human description'))
        self.assertEqual({v['name'] for v in issue['labels']},{'personal','wf'})
        self.assertEqual(len(self.t.list()),1)
        self.t.adopt(1,issue['fingerprint'],{'slug':'manual','depends':[]})
        self.assertEqual(len(tracker.META.findall(self.api.issues[0]['body'])),1)

    def test_adoption_preserves_exact_body_and_rejects_stale_or_conflicting_metadata(self):
        original='Description  \n\n'
        self.api.issues.append({'number':1,'title':'Manual task','body':original,'state':'open','state_reason':None,'labels':[{'name':'personal'}]})
        raw=self.t.get(1,raw=True)
        self.api.issues[0]['title']='Changed'
        with self.assertRaises(tracker.Blocked): self.t.adopt(1,raw['fingerprint'],{'slug':'manual','depends':[]})
        self.assertEqual(self.api.issues[0]['body'],original)
        raw=self.t.get(1,raw=True)
        issue=self.t.adopt(1,raw['fingerprint'],{'slug':'changed','depends':[]})
        self.assertTrue(issue['body'].startswith(original+'\n\n```wf-task'))
        with self.assertRaises(tracker.Blocked): self.t.adopt(1,issue['fingerprint'],{'slug':'other','depends':[]})

    def test_incomplete_metadata_blocks_adoption(self):
        self.api.issues.append({'number':1,'title':'Task','body':'Text\n```wf-task\n{', 'state':'open','state_reason':None,'labels':[]})
        with self.assertRaises(tracker.Blocked): self.t.get(1,raw=True)
        self.assertEqual(self.api.mutations,[])

    def test_native_blockers_are_paginated_and_cross_repository_blocks(self):
        issue=lambda n: {'number':n,'repository_url':'https://api.github.com/repos/owner/repo'}
        with patch.object(self.t,'request',side_effect=[list(map(issue,range(1,101))),[issue(101)]]) as request:
            self.assertEqual(len(self.t.blockers(200)),101)
            self.assertEqual(request.call_count,2)
        with patch.object(self.t,'request',return_value=[{'number':1,'repository_url':'https://api.github.com/repos/other/repo'}]):
            with self.assertRaises(tracker.Blocked): self.t.blockers(200)

    def test_adoption_detects_concurrent_change_after_write(self):
        self.api.issues.append({'number':1,'title':'Task','body':'Text','state':'open','state_reason':None,'labels':[]})
        raw=self.t.get(1,raw=True)
        request=self.api.request
        def mutate(method,path,data=None):
            result=request(method,path,data)
            if method=='PATCH': self.api.issues[0]['title']='Concurrent edit'
            return result
        with patch.object(self.api,'request',side_effect=mutate):
            with self.assertRaises(tracker.Blocked): self.t.adopt(1,raw['fingerprint'],{'slug':'task','depends':[]})

    def legacy_backlog(self):
        (self.root/'docs').mkdir()
        p=self.root/'docs/BACKLOG.md'
        p.write_text('## Open\n\n| # | Stage | Описание | Приоритет | Depends | Source | Context | Suggested next step | Добавлено | Slug |\n|---|---|---|---|---|---|---|---|---|---|\n| 9 | — | Foundation | P1 | — | user | Context | `$wf #9` | 2026-11-17 | foundation |\n\n## Done\n\n| # | Описание | Slug | Date |\n|---|---|---|---|\n| 75 | — | Historical task | P2 | — | user | Context | next | 2026-01-01 | old |\n')
        self.git('add','docs/BACKLOG.md');self.git('commit','-m','backlog')
        return p

    def test_migration_historical_shape_and_human_edit_survives_retry(self):
        self.legacy_backlog()
        self.api.created_then_timeout=True
        with self.assertRaises(tracker.Blocked):self.t.migrate()
        self.api.issues[0]['body']='Human requirements\n'+self.api.issues[0]['body']
        with self.assertRaises(tracker.Blocked):self.t.migrate()
        self.assertTrue(self.api.issues[0]['body'].startswith('Human requirements'))
        self.assertEqual(len(self.api.issues),1)

    def test_active_task_blocks_migration_and_legacy_collision_is_not_ownership(self):
        issue=self.create()
        self.legacy_backlog()
        control=self.root/'.git/wf';control.mkdir();(control/'guard').write_text('')
        import json
        path=control/'state.json'
        path.write_text(json.dumps({'hub':str(self.root),'tasks':{'T1_old':{'lifecycle':'closed','result_commit':'old'}},'owners':{}}))
        # Historic numeric collision must not be treated as Github ownership.
        backlog_text=(self.root/'docs/BACKLOG.md').read_text()
        (self.root/'docs/BACKLOG.md').unlink()
        self.t.start(1,issue['fingerprint'])
        (self.root/'docs/BACKLOG.md').write_text(backlog_text)
        path.write_text(json.dumps({'hub':str(self.root),'tasks':{'T9_active':{'lifecycle':'active'}},'owners':{}}))
        with self.assertRaises(tracker.Blocked):self.t.migrate()
        self.assertEqual(len(self.api.issues),1)

    def test_unknown_legacy_stage_cannot_be_normalized_to_ready(self):
        path=self.legacy_backlog()
        original=path.read_text()
        path.write_text(original.replace('| 9 | — |','| 9 | invalid-state |'))
        self.git('add','docs/BACKLOG.md');self.git('commit','-m','invalid stage')
        with self.assertRaisesRegex(tracker.Blocked,'stage'):
            self.t.migrate()
        self.assertEqual(self.api.mutations,[])
        self.assertFalse((self.root/'.wf/operations/tracker-migration.json').exists())
        path.write_text(original)
        self.git('add','docs/BACKLOG.md');self.git('commit','-m','corrected stage')
        self.assertEqual(self.t.migrate()['mapping'],{'9':1})

    def test_invalid_source_leaves_no_barrier_and_corrected_source_migrates(self):
        path=self.legacy_backlog()
        path.write_text(path.read_text().replace('| P1 | — |','| P1 | #9 |'))
        self.git('add','docs/BACKLOG.md');self.git('commit','-m','cycle')
        with self.assertRaises(tracker.Blocked):self.t.migrate()
        journal=self.root/'.wf/operations/tracker-migration.json'
        self.assertFalse(journal.exists())
        self.assertEqual(self.api.issues,[])
        path.write_text(path.read_text().replace('| P1 | #9 |','| P1 | — |'))
        self.git('add','docs/BACKLOG.md');self.git('commit','-m','correct dependency')
        self.assertEqual(self.t.migrate()['phase'],'complete')
        self.assertEqual(len(self.api.issues),1)

    def test_bound_repository_override_is_rejected_before_writes(self):
        self.create()
        before=(self.root/'.wf-tracker.json').read_bytes()
        self.git('remote','add','other','https://github.com/other/repo.git')
        count=len(self.api.mutations)
        with self.assertRaises(tracker.Blocked):tracker.Tracker(self.root,repository='other/repo',api=self.api)
        self.assertEqual((self.root/'.wf-tracker.json').read_bytes(),before)
        self.assertEqual(len(self.api.mutations),count)

    def test_third_reopening_cannot_replay_second_delivery(self):
        self.test_reopened_issue_delivers_exact_registered_run_and_preserves_history()
        import json
        record=json.loads(re.search(r'```wf-result\n(.*?)\n```',self.api.comments[1][-1]['body'],re.S)[1])
        self.api.issues[0].update(state='open',state_reason='reopened')
        self.api.events[1].append({'id':2,'event':'reopened'})
        current=self.t.get(1)
        with patch.dict(os.environ,self.remote_transport(self.root.parent/'remote.git')):
            with self.assertRaises(tracker.Blocked):self.t.complete(1,current['fingerprint'])
            with self.assertRaises(tracker.Blocked):self.t.complete(1,record['fingerprint'])
        self.assertEqual(self.t.get(1)['state'],'open')
        self.assertEqual(len(self.api.comments[1]),2)

    def test_migration_preserves_next_step_and_remaps_commands(self):
        path=self.legacy_backlog()
        path.write_text(path.read_text().replace('`$wf #9`','Publish /privacy after checking suppliers; `$wf #9`').replace('| user | Context |','| user | Context #9 |'))
        self.git('add','docs/BACKLOG.md');self.git('commit','-m','next step')
        self.t.migrate()
        issue=self.t.get(1)
        self.assertIn('Publish /privacy after checking suppliers; `$wf #1`',issue['body'])
        self.assertEqual(issue['metadata']['next_step'],'Publish /privacy after checking suppliers; `$wf #1`')
        self.assertEqual(issue['metadata']['context'],'Context #1')

    def test_completed_migration_and_fresh_clone_retry_are_read_only(self):
        self.legacy_backlog()
        result=self.t.migrate()
        self.api.issues[0]['body']='Human edit\n'+self.api.issues[0]['body']
        self.api.issues[0]['labels']=[{'name':'wf'},{'name':'priority:P2'}]
        self.api.issues[0].update(state='closed',state_reason='completed')
        view=(self.root/'docs/BACKLOG.md').read_bytes()
        import copy
        issue=copy.deepcopy(self.api.issues[0])
        self.api.mutations.clear()
        self.assertEqual(self.t.migrate(),result)
        (self.root/'.wf/operations/tracker-migration.json').unlink()
        self.assertEqual(tracker.Tracker(self.root,api=self.api).migrate(),result)
        self.assertEqual(self.api.mutations,[])
        self.assertEqual(self.api.issues[0],issue)
        self.assertEqual((self.root/'docs/BACKLOG.md').read_bytes(),view)

    def test_close_detects_requirements_changed_during_patch(self):
        issue=self.create()
        remote=self.root.parent/'remote.git'
        subprocess.run(['git','clone','--bare',str(self.root),str(remote)],check=True,capture_output=True)
        self.t.awaiting_push(1,issue['fingerprint'],self.git('rev-parse','HEAD'),'main')
        request=self.api.request
        def drift(method,path,data=None):
            result=request(method,path,data)
            if method=='PATCH' and data.get('state')=='closed':
                self.api.issues[0]['title']='Human changed requirements'
            return result
        self.api.request=drift
        with patch.dict(os.environ,self.remote_transport(remote)):
            with self.assertRaisesRegex(tracker.Blocked,'conflict'):self.t.complete(1,issue['fingerprint'])
        self.assertEqual(self.api.issues[0]['title'],'Human changed requirements')
        self.assertEqual(self.api.issues[0]['state'],'closed')

    def test_corrupted_resume_rows_are_rejected_before_remote_mutation(self):
        self.legacy_backlog()
        self.api.fail=True
        with self.assertRaises(tracker.Blocked):self.t.migrate()
        import json
        journal=self.root/'.wf/operations/tracker-migration.json'
        data=json.loads(journal.read_text())
        data['rows']['Open']['9']['Описание']='Unapproved replacement'
        journal.write_text(json.dumps(data))
        self.api.fail=False
        self.api.mutations.clear()
        with self.assertRaises(tracker.Blocked):self.t.migrate()
        self.assertEqual(self.api.mutations,[])
        self.assertEqual(self.api.issues,[])

    def test_mutations_reject_stale_task_worktree_outside_hub(self):
        self.legacy_backlog()
        worktree=self.root.parent/'old-task'
        self.git('worktree','add','--detach',str(worktree),'HEAD')
        control=self.root/'.git/wf';control.mkdir();(control/'guard').write_text('')
        import json
        (control/'state.json').write_text(json.dumps({'hub':str(self.root),'tasks':{},'owners':{}}))
        old_view=(worktree/'docs/BACKLOG.md').read_bytes()
        stale=tracker.Tracker(worktree,repository='owner/repo',api=self.api)
        with self.assertRaises(tracker.Blocked):stale.migrate()
        with self.assertRaises(tracker.Blocked):stale.refresh()
        self.assertEqual((worktree/'docs/BACKLOG.md').read_bytes(),old_view)
        self.assertFalse((worktree/'.wf-tracker.json').exists())
        self.assertEqual(self.api.mutations,[])

    def test_non_github_host_with_github_path_uses_local_backend(self):
        self.git('remote','set-url','origin','https://gitlab.example.test/team/github.com-migration.git')
        self.assertEqual(tracker.Tracker(self.root).backend,'local')
        self.git('remote','set-url','origin','git@gitlab.example.test:team/github.com-migration.git')
        self.assertEqual(tracker.Tracker(self.root).backend,'local')

    def test_local_selection_and_ambiguous_remote(self):
        self.git('remote','remove','origin')
        self.assertEqual(tracker.Tracker(self.root).backend,'local')
        self.git('remote','add','one','https://github.com/owner/one.git')
        self.git('remote','add','two','git@github.com:owner/two.git')
        with self.assertRaises(tracker.Blocked): tracker.Tracker(self.root)

    def test_off_github_url_and_cycles_are_rejected(self):
        with self.assertRaises(tracker.Blocked): tracker.repository_name('https://github.com.evil.test/o/r')
        self.create('first',['issue:2']);second=self.create('second',['issue:1'])
        with self.assertRaises(tracker.Blocked): self.t.start(2,second['fingerprint'])


    def pause_artifacts(self, project, task, source):
        directory = project / '.wf/artifacts' / task
        directory.mkdir(parents=True)
        header = f'<!-- wf-schema: 2 -->\nSource {source}\n'
        status = directory / 'STATUS.md'
        status.write_text(header + f'Phase: plan\nNext action: $wf implement {task}\n')
        (directory / 'TASKS.md').write_text(header + '- [ ] Implement agreed work\n')
        return status

    def test_pause_and_resume_preserve_the_exact_github_run(self):
        issue = self.create('Task', ['issue:2'])
        dep = self.create('Dependency')
        expected = issue['fingerprint']
        self.api.issues[1].update(state='closed', state_reason='completed')
        self.t.start(1, expected)
        workspace = tracker.workspace
        workspace.init(workspace.parser().parse_args(['init', '--hub', str(self.root), '--target', 'main']))
        task = 'T1_task'
        run = workspace.start(workspace.parser().parse_args([
            'start', '--hub', str(self.root), '--target', 'main', '--task', task,
            '--issue-repository', 'owner/repo', '--issue-number', '1', '--in-place',
            '--owner', 'owner', '--path', 'initial',
        ]))
        status = self.pause_artifacts(self.root, task, 'issue: owner/repo#1')
        before = status.read_bytes()
        self.api.issues[0]['labels'].append({'name': 'personal'})
        with patch.dict(os.environ, {'WF_OWNER_TOKEN': 'other'}):
            with self.assertRaisesRegex(tracker.Blocked, 'ownership'):
                self.t.pause(1, expected, task)
        with patch.dict(os.environ, {'WF_OWNER_TOKEN': 'owner'}):
            paused = self.t.pause(1, expected, task)
            self.assertEqual(paused['fingerprint'], expected)
            self.t.refresh()
            row = next(line for line in self.t.view.read_text().splitlines()
                       if line.startswith('| [#1]('))
            self.assertEqual(row.split('|')[2].strip(), 'paused')
            self.assertNotIn('$wf #1', row)
            mutations = len(self.api.mutations)
            self.t.pause(1, expected, task)
            self.assertEqual(len(self.api.mutations), mutations)
        current = ['--hub', str(self.root), '--task', task, '--owner', 'owner']
        workspace.current(workspace.parser().parse_args(['current', 'release', *current]))
        with self.assertRaisesRegex(tracker.Blocked, 'checkout reserved'):
            workspace.start(workspace.parser().parse_args([
                'start', '--hub', str(self.root), '--target', 'main', '--task', 'L_other',
                '--in-place', '--owner', 'other', '--path', 'initial',
            ]))
        workspace.current(workspace.parser().parse_args(['current', 'claim', *current]))
        with patch.dict(os.environ, {'WF_OWNER_TOKEN': 'owner'}):
            self.api.issues[1].update(state='open', state_reason=dep['state_reason'])
            with self.assertRaisesRegex(tracker.Blocked, 'dependency is not completed'):
                self.t.start(1, expected, task)
            self.assertIn(' | paused | ', self.t.render([self.t.get(1)]))
            self.api.issues[1].update(state='closed', state_reason='completed')
            with self.assertRaisesRegex(tracker.Blocked, 'exact run'):
                self.t.start(1, expected)
            resumed = self.t.start(1, expected, task)
        self.assertEqual({label['name'] for label in resumed['labels']} & {'wf:paused', 'wf:in-progress', 'personal'}, {'wf:in-progress', 'personal'})
        self.assertEqual(status.read_bytes(), before)
        state = json.loads((self.root / '.git/wf/state.json').read_text())
        self.assertEqual(state['tasks'], {task: run})

    def test_legacy_local_pause_uses_existing_discovery_binding(self):
        self.git('remote', 'remove', 'origin')
        local = tracker.Tracker(self.root)
        local.view.parent.mkdir()
        local.view.write_text('## Open\n| # | Stage | Slug |\n| 1 | in-progress | task |\n')
        workspace = tracker.workspace
        workspace.init(workspace.parser().parse_args(['init', '--hub', str(self.root), '--target', 'main']))
        status = self.pause_artifacts(self.root, 'task', 'backlog: #1')
        status.write_text(status.read_text().replace('Phase: plan', 'Phase: discovery'))
        (status.parent / 'TASKS.md').write_text('<!-- wf-schema: 2 -->\n- [ ] Discovery\n')
        lock = workspace.parser().parse_args([
            'lock', '--hub', str(self.root), '--resource', 'task-task', '--owner', 'owner',
        ])
        workspace.ownership(lock)
        expected = workspace.backlog(workspace.parser().parse_args(['backlog', 'read', '--hub', str(self.root)]))['sha256']
        with patch.dict(os.environ, {'WF_OWNER_TOKEN': 'owner'}):
            paused = local.prepare_stage(1, expected, 'task', 'paused')
        self.assertIn('| 1 | paused | task |', paused['text'])
        self.assertFalse((self.root / '.wf/artifacts/T1_task').exists())

    def test_github_pause_requires_open_started_pre_implementation_run(self):
        issue = self.create()
        expected = issue['fingerprint']
        task = 'T1_task'
        with self.assertRaisesRegex(tracker.Blocked, 'started'):
            self.t.pause(1, expected, task)
        self.t.start(1, expected)
        with self.assertRaisesRegex(tracker.Blocked, 'exact run'):
            self.t.pause(1, expected, task)
        self.api.issues[0].update(state='closed', state_reason='completed')
        with self.assertRaisesRegex(tracker.Blocked, 'open'):
            self.t.pause(1, self.t.get(1)['fingerprint'], task)

    def test_local_pause_uses_row_cas_and_stops_at_implement(self):
        self.git('remote', 'remove', 'origin')
        local = tracker.Tracker(self.root)
        local.view.parent.mkdir()
        backlog = ('## Open\r\n| # | Stage | Описание | Depends | Slug |\r\n'
                   '|---|---|---|---|---|\r\n| 1 | in-progress | A \\| B | — | task |\r\n'
                   '| 2 | — | Other task | #1 | other |\r\n')
        local.view.write_bytes(backlog.encode())
        workspace = tracker.workspace
        workspace.init(workspace.parser().parse_args(['init', '--hub', str(self.root), '--target', 'main']))
        task = 'T1_task'
        read_args = workspace.parser().parse_args(['backlog', 'read', '--hub', str(self.root)])
        workspace.start(workspace.parser().parse_args([
            'start', '--hub', str(self.root), '--target', 'main', '--task', task,
            '--in-place', '--backlog-id', '1', '--owner', 'owner', '--path', 'initial',
        ]))
        status = self.pause_artifacts(self.root, task, 'backlog: #1')
        before = status.read_bytes()
        expected = workspace.backlog(read_args)['sha256']
        with patch.dict(os.environ, {'WF_OWNER_TOKEN': 'owner'}):
            paused = local.prepare_stage(1, expected, task, 'paused')
            self.assertEqual(paused['text'], backlog.replace('in-progress', 'paused'))
            path = self.root / 'candidate.md'
            path.write_bytes(paused['text'].encode())
            write_args = ['backlog', 'write', '--hub', str(self.root), '--input', str(path), '--expected']
            receipt = workspace.backlog(workspace.parser().parse_args([*write_args, paused['sha256']]))
            self.assertEqual(local.get(1)['Stage'], 'paused')
            self.assertEqual(local.prepare_stage(1, receipt['sha256'], task, 'paused')['text'], paused['text'])
            with self.assertRaisesRegex(tracker.Blocked, 'backlog changed'):
                local.prepare_stage(1, expected, task, 'in-progress')
            local.view.write_bytes(paused['text'].replace('B | — |', 'B | #2 |').encode())
            blocked = workspace.backlog(read_args)['sha256']
            with self.assertRaisesRegex(tracker.Blocked, 'dependency is not completed'):
                local.prepare_stage(1, blocked, task, 'in-progress')
            self.assertEqual(local.get(1)['Stage'], 'paused')
            local.view.write_bytes(paused['text'].encode())
            resumed = local.prepare_stage(1, receipt['sha256'], task, 'in-progress')
            self.assertEqual(resumed['text'], backlog)
            path.write_bytes(resumed['text'].encode())
            workspace.backlog(workspace.parser().parse_args([*write_args, resumed['sha256']]))
            self.assertEqual(status.read_bytes(), before)
            status.write_bytes(before + b'Implementation started: yes\n')
            with self.assertRaisesRegex(tracker.Blocked, 'implementation'):
                local.prepare_stage(1, expected, task, 'paused')
        self.assertEqual(local.view.read_bytes(), backlog.encode())


if __name__=='__main__':unittest.main()
