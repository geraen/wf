#!/usr/bin/env python3
"""WF tracker: GitHub authoritative tasks and an explicitly refreshed local overview."""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import wf_workspace as workspace

Blocked = workspace.Blocked
TRACKER_ERRORS = (Blocked, OSError, ValueError, TypeError, KeyError, RecursionError,
                  HTTPException, subprocess.SubprocessError)
MARKER = '<!-- wf-github-overview: 1 -->'
META = re.compile(r'^```wf-task\n(.*?)\n```\s*$', re.M | re.S)
REPO = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
IN_PROGRESS = 'wf:in-progress'
PAUSED = 'wf:paused'
AWAITING_PUSH = 'wf:awaiting-push'


class APIError(Blocked):
    def __init__(self, status):
        self.status = status
        super().__init__(f'GitHub API HTTP {status}')


def require(value, message):
    if not value: raise Blocked(message)


def repository_name(value):
    if REPO.fullmatch(value) and '..' not in value.split('/'): return value.removesuffix('.git')
    match = re.fullmatch(r'(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([^/]+/[^/]+?)(?:\.git)?/?', value)
    require(match and REPO.fullmatch(match[1]), 'expected a github.com owner/repository')
    return match[1]


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def task_body(description, metadata):
    require(not META.search(description), 'description already contains wf-task metadata')
    return description.rstrip()+'\n\n```wf-task\n'+json.dumps(metadata, ensure_ascii=False, indent=2)+'\n```\n'


def metadata(body):
    blocks = META.findall(body or '')
    openings = re.findall(r'^\s*```\s*wf-task\b', body or '', re.M | re.I)
    require(len(blocks)==1 and len(openings)==1, 'expected exactly one wf-task metadata block')
    value = json.loads(blocks[0])
    require(isinstance(value,dict), 'invalid task metadata')
    require(isinstance(value.get('depends', []),list), 'dependencies must be a list')
    deps=value.get('depends',[])
    require(len(set(deps))==len(deps) and all(isinstance(v,str) and re.fullmatch(r'(issue|legacy):[1-9][0-9]*',v) for v in deps), 'invalid/duplicate dependency')
    slug=value.get('slug','')
    require(not slug or re.fullmatch(r'[a-z0-9][a-z0-9-]*',slug), 'invalid task slug')
    return value


def issue_with_metadata(issue, allow_unmanaged=False):
    require('pull_request' not in issue,'pull request is not a task')
    result=dict(issue)
    if allow_unmanaged and not META.search(issue.get('body') or ''):
        require(not re.search(r'^\s*```\s*wf-task\b', issue.get('body') or '', re.M | re.I),
                'invalid or incomplete wf-task metadata')
    result['metadata']=None if allow_unmanaged and not META.search(issue.get('body') or '') else metadata(issue.get('body',''))
    return result


def normalized(issue, allow_unmanaged=False, generation=0):
    result=issue_with_metadata(issue,allow_unmanaged)
    result['generation']=generation
    result['fingerprint']=digest({'generation':generation,**{k:issue.get(k) for k in ('number','title','body','state','state_reason')}})
    return result


def label_names(issue):
    return {label['name'] if isinstance(label, dict) else label for label in issue.get('labels', [])}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise Blocked('GitHub redirected the request; verify repository binding explicitly')


class GitHubAPI:
    def __init__(self): self.token=None

    def request(self,method,path,data=None):
        require(path.startswith('/repos/') and not path.startswith('//'), 'invalid API path')
        if self.token is None:
            self.token=os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
            if not self.token:
                env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
                result=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',text=True,capture_output=True,env={**env,'GIT_TERMINAL_PROMPT':'0'},timeout=20)
                if result.returncode:
                    if 'failed to get: -50' in result.stderr:
                        raise Blocked('Git credential helper could not access macOS Keychain (error -50); check sandbox permissions or use an authorized environment')
                    raise Blocked('Git credential lookup failed; check the configured helper and its access permissions')
                self.token=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line).get('password')
            require(self.token,'no GitHub token available')
        req=urllib.request.Request('https://api.github.com'+path,method=method,data=None if data is None else json.dumps(data).encode(),headers={'Authorization':'Bearer '+self.token,'Accept':'application/vnd.github+json','Content-Type':'application/json','User-Agent':'WF-tracker'})
        try:
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as response:
                raw=response.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as error: raise APIError(error.code) from None
        except (urllib.error.URLError,TimeoutError) as error: raise Blocked('GitHub request failed; preserve pending operation and inspect before retry') from None


def parse_backlog(text, stage_locations=None):
    result={'Open':{},'Done':{}}
    section=None
    headers=None
    for index, line in enumerate(text.splitlines()):
        if line.startswith('## '):
            section=line[3:].strip();headers=None
        if section not in result or not line.startswith('|'): continue
        cells=[v.strip().replace('\\|','|') for v in re.split(r'(?<!\\)\|',line.strip().strip('|'))]
        if cells[0]=='#':headers=cells;continue
        if not cells[0].isdigit():continue
        if section=='Done' and len(cells)==10 and headers and len(headers)==4:
            # Historical Done rows occasionally retained the old Open shape.
            cells=[cells[0],cells[2],cells[9],cells[8]]
        require(headers and len(cells)==len(headers),'malformed backlog row '+cells[0])
        number=cells[0]
        require(not any(number in rows for rows in result.values()),'duplicate legacy task '+number)
        result[section][number]=dict(zip(headers,cells))
        if stage_locations is not None and section == 'Open' and headers.count('Stage') == 1:
            stage_locations[number] = (index, headers.index('Stage') + 1)
    return result


class Tracker:
    def __init__(self,project,repository=None,api=None):
        proof=workspace.preflight(argparse.Namespace(project=str(project)))
        self.project=Path(proof['project'])
        _,self.control=workspace.control(self.project)
        config_path=workspace.safe_path(self.project/'.wf-tracker.json')
        self.config=json.loads(config_path.read_text()) if config_path.exists() else {}
        require(not self.config or self.config.get('schema')==1,'unsupported tracker binding')
        candidates=set()
        for remote in workspace.git(self.project,'remote').splitlines():
            value=workspace.git(self.project,'remote','get-url',remote)
            url=urllib.parse.urlsplit(value)
            host=url.hostname if url.scheme else value.split(':',1)[0].split('@')[-1] if ':' in value else None
            if host and host.lower()=='github.com':
                candidates.add(repository_name(value))
        require(not self.config or self.config.get('backend')!='github' or self.config.get('repository'),'GitHub binding requires repository')
        migration=self.config.get('migration')
        if migration:
            require(isinstance(migration,dict) and re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',migration.get('source_commit','')) and migration.get('source_path')=='docs/BACKLOG.md','invalid legacy source proof')
        require(not repository or not self.config.get('repository') or repository_name(repository)==repository_name(self.config['repository']),'explicit repository conflicts with saved tracker binding')
        selected=repository or self.config.get('repository')
        if selected:
            self.repository=repository_name(selected)
            require(not candidates or self.repository in candidates,'tracker binding differs from Git remote')
        else:
            require(len(candidates)<=1,'multiple GitHub repositories; bind explicitly with --repository')
            self.repository=next(iter(candidates),None)
        require(self.config.get('backend','github' if self.repository else 'local') in ('github','local'),'unknown tracker backend')
        require(not (self.repository and self.config.get('backend')=='local'),'GitHub project cannot silently use local tracker')
        self.backend='github' if self.repository else 'local'
        self.api=api or GitHubAPI()
        self.prefix='/repos/'+self.repository if self.repository else None
        self.operations=workspace.safe_path(self.control.parent/'wf-tracker')
        self.view=workspace.safe_path(self.project/'docs/BACKLOG.md')

    @property
    def migration_required(self):
        return self.backend=='github' and self.view.exists() and not self.view.read_text().startswith(MARKER)

    def ready(self):
        require(self.backend=='github','local task mutations use wf_workspace backlog read/write')
        require(not self.migration_required,'legacy backlog requires explicit migration before GitHub task writes')
        if not self.config:
            self.config={'schema':1,'backend':'github','repository':self.repository}
            self.write_json(self.project/'.wf-tracker.json',self.config)

    def request(self,method,path,data=None):
        require(self.backend=='github','operation belongs to the local WF backlog contract')
        return self.api.request(method,self.prefix+path,data)

    def all_issues(self):
        values=[]
        for page in range(1,10001):
            batch=self.request('GET',f'/issues?state=all&per_page=100&page={page}')
            require(isinstance(batch,list),'invalid GitHub issue list')
            values.extend(v for v in batch if 'pull_request' not in v)
            if len(batch)<100:return values
        raise Blocked('issue pagination exceeded safety limit')

    def list(self, *, overview=False):
        if self.backend=='local':
            return parse_backlog(self.view.read_text() if self.view.exists() else '')
        issues=[v for v in self.all_issues() if 'wf' in label_names(v)]
        if overview:
            # Display only: deliberately omit generation/fingerprint. A mutation
            # must obtain the selected issue through get() and its fresh history.
            results = [issue_with_metadata(v) for v in issues]
            for result in results:
                result.pop('generation', None)
                result.pop('fingerprint', None)
            return results
        with ThreadPoolExecutor(max_workers=8) as pool:
            generations=pool.map(self.generation,(v['number'] for v in issues))
            return [normalized(v,generation=g) for v,g in zip(issues,generations)]

    def get(self,number,raw=False):
        require(type(number) is int and number>0,'invalid issue number')
        if self.backend=='local':
            for section,rows in self.list().items():
                if str(number) in rows:return {'section':section,**rows[str(number)]}
            raise Blocked('local task not found')
        return normalized(self.request('GET',f'/issues/{number}'),allow_unmanaged=raw,generation=self.generation(number))

    def blockers(self,number):
        require(self.backend=='github' and type(number) is int and number>0,'GitHub issue required')
        result=[]
        for page in range(1,10001):
            batch=self.request('GET',f'/issues/{number}/dependencies/blocked_by?per_page=100&page={page}')
            require(isinstance(batch,list),'invalid issue dependencies response')
            for item in batch:
                require(isinstance(item,dict) and type(item.get('number')) is int and item['number']>0 and 'pull_request' not in item,'invalid blocking issue')
                require((item.get('repository_url') or '').lower()==('https://api.github.com/repos/'+self.repository).lower(),'cross-repository or unidentified blocker')
                result.append('issue:'+str(item['number']))
            if len(batch)<100:
                require(len(result)==len(set(result)),'duplicate blockers')
                return sorted(result)
        raise Blocked('issue dependencies pagination exceeded safety limit')

    def generation(self,number):
        reopened=[]
        for page in range(1,10001):
            batch=self.request('GET',f'/issues/{number}/events?per_page=100&page={page}')
            require(isinstance(batch,list),'invalid issue events response')
            for event in batch:
                if event.get('event')=='reopened':
                    require(type(event.get('id')) is int and event['id']>0,'invalid reopened event identity')
                    reopened.append(event)
            if len(batch)<100:
                return max(reopened,key=lambda e:(e.get('created_at') or '',e['id']))['id'] if reopened else 0
        raise Blocked('issue event pagination exceeded safety limit')

    @contextmanager
    def guard(self):
        # Separate control subdirectory avoids recursive locking of workspace guard.
        require(self.backend=='github','local mutations use the existing WF backlog contract')
        state_path=workspace.safe_path(self.control/'state.json')
        if state_path.exists():
            with workspace.guard(self.control,read_only=True):
                state=json.loads(state_path.read_text())
                require(isinstance(state.get('hub'),str) and workspace.safe_path(state['hub'])==self.project,'tracker mutations require the canonical hub checkout')
        root=self.operations
        with workspace.guard(root,create=True):yield root

    def write_json(self,path,value):
        path=workspace.safe_path(path)
        workspace.atomic_bytes(path,(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode(),path.stat().st_mode & 0o777 if path.exists() else 0o644)

    def owned(self,number):
        state=self.control/'state.json'
        if not state.exists():return
        value=json.loads(workspace.safe_path(state).read_text())
        for task,record in value.get('tasks',{}).items():
            if record.get('tracker')=={'backend':'github','repository':self.repository,'number':number} and record.get('lifecycle')!='closed':
                owner=os.environ.get('WF_OWNER_TOKEN')
                require(owner and value.get('owners',{}).get('task-'+task)==owner,'registered task requires its WF_OWNER_TOKEN ownership')
                if record.get('location')=='current':
                    require(value['owners'].get('integration')==owner,'current task requires integration ownership')

    def fresh(self,number,expected):
        issue=self.get(number)
        require(expected and issue['fingerprint']==expected,'task changed; reread and revalidate scope')
        return issue

    def labels(self,number,add=(),remove=()):
        for name in add:
            encoded=urllib.parse.quote(name,safe='')
            try:self.request('GET','/labels/'+encoded)
            except APIError as error:
                if error.status!=404:raise
                try:self.request('POST','/labels',{'name':name,'color':'6e7781'})
                except APIError as error:
                    if error.status!=422:raise
                    self.request('GET','/labels/'+encoded)
        if add:self.request('POST',f'/issues/{number}/labels',{'labels':list(add)})
        names = label_names(self.get(number)) if remove else set()
        for name in remove:
            if name in names:self.request('DELETE',f'/issues/{number}/labels/'+urllib.parse.quote(name,safe=''))

    def create(self,title,body,operation):
        require(bool(title.strip()),'empty title')
        metadata(body)
        require(re.fullmatch(r'[A-Za-z0-9_-]{1,100}',operation or ''),'stable --operation identifier required')
        with self.guard() as root:
            self.ready()
            return self._create(title,body,operation,root)

    def _create(self,title,body,operation,root):
        path=workspace.safe_path(root/(operation+'.json'))
        marker='<!-- wf-operation: '+operation+' -->'
        intended=digest({'repository':self.repository,'title':title,'body':body})
        old=json.loads(path.read_text()) if path.exists() else None
        require(not old or old.get('intended')==intended,'operation id reused for different task')
        matches=[v for v in self.all_issues() if marker in (v.get('body') or '')]
        require(len(matches)<=1,'duplicate operation markers; manual reconciliation needed')
        if matches:
            require(old is not None,'operation marker exists without local provenance')
            self.write_json(path,{'intended':intended,'number':matches[0]['number'],'phase':'created'})
            return self.get(matches[0]['number'])
        require(not old,'creation outcome unknown; do not blindly repeat POST')
        # Label preconditions must not leave an uncertain issue-creation barrier.
        for name in ('wf',):
            try:self.request('GET','/labels/'+name)
            except APIError as error:
                if error.status!=404:raise
                self.request('POST','/labels',{'name':name,'color':'6e7781'})
        self.write_json(path,{'intended':intended,'phase':'pending'})
        issue=self.request('POST','/issues',{'title':title,'body':body.rstrip()+'\n\n'+marker+'\n','labels':['wf']})
        self.write_json(path,{'intended':intended,'number':issue['number'],'phase':'created'})
        return self.get(issue['number'])

    def adopt(self,number,expected,meta):
        with self.guard():
            self.ready()
            self.owned(number)
            issue=self.get(number,raw=True)
            require(issue['fingerprint']==expected,'task changed; reread before adoption')
            require(issue['state']=='open','only an open issue can be adopted')
            if issue['metadata'] is None:
                original=issue.get('body') or ''
                body=original+'\n\n```wf-task\n'+json.dumps(meta,ensure_ascii=False,indent=2)+'\n```\n'
                metadata(body)
                self.request('PATCH',f'/issues/{number}',{'body':body})
                current=self.get(number)
                require(current['body']==body and current['title']==issue['title'] and current['state']==issue['state'] and current['state_reason']==issue['state_reason'] and current['generation']==issue['generation'],'task changed during adoption')
            else:
                require(issue['metadata']==meta,'already managed task has different metadata')
            self.labels(number,add=['wf'])
            result=self.get(number)
            require(result['fingerprint']==(current if issue['metadata'] is None else issue)['fingerprint'] and label_names(issue)<=label_names(result) and 'wf' in label_names(result),'task or labels changed during adoption')
            return result

    def update(self,number,expected,title=None,body=None):
        with self.guard():
            self.ready()
            self.owned(number)
            before=self.fresh(number,expected)
            changes={}
            if title is not None:require(bool(title.strip()),'empty title');changes['title']=title
            if body is not None:
                metadata(body)
                markers=re.findall(r'<!-- wf-operation: [A-Za-z0-9_-]+ -->',before.get('body',''))
                for marker in markers:
                    if marker not in body:body=body.rstrip()+'\n\n'+marker+'\n'
                changes['body']=body
            require(changes,'no update supplied')
            self.request('PATCH',f'/issues/{number}',changes)
            after=self.get(number)
            require(all(after[k]==v for k,v in changes.items()),'GitHub did not preserve intended update; inspect state')
            return after

    def dependencies(self,number,visiting=None):
        visiting=set() if visiting is None else visiting
        require(number not in visiting,'cyclic issue dependencies')
        visiting=visiting|{number}
        issue=self.get(number)
        for dep in issue['metadata'].get('depends',[]):
            kind,value=dep.split(':');n=int(value)
            if kind=='legacy':
                proof=self.config.get('migration',{})
                require(value in proof.get('legacy_done',{}),'missing legacy completion proof '+dep)
                source=workspace.git(self.project,'show',proof['source_commit']+':'+proof['source_path'])
                rows=parse_backlog(source)
                require(value in rows['Done'] and rows['Done'][value]==proof['legacy_done'][value],'legacy completion proof changed '+dep)
            else:
                other=self.get(n)
                if other['state']!='closed':self.dependencies(n,visiting)
                require(other['state']=='closed' and other.get('state_reason')=='completed','dependency is not completed: '+dep)
        return issue

    def pre_implementation_run(self, number, task, legacy_slug=None):
        require(task and (self.control / 'state.json').is_file(), 'an exact run is required')
        workspace.key(task)
        with workspace.guard(self.control, read_only=True):
            state = workspace.load(self.control)
            workspace.require_hub(self.project, state)
            record = state['tasks'].get(task)
            owners = state['owners']
            owner = os.environ.get('WF_OWNER_TOKEN')
            if record is None:
                require(self.backend == 'local' and legacy_slug, 'an exact run is required')
                keys = (f'T{number}_{legacy_slug}', legacy_slug)
                paths = [workspace.safe_path(self.project / '.wf/artifacts' / key) for key in keys]
                require([p.name for p in paths if p.exists()] == [task], 'an exact legacy run is required')
                require(not any(p.name in state['tasks'] for p in paths), 'legacy run conflicts with a registry binding')
                root = self.project
            else:
                workspace.validate_binding(self.control, task, record, state['target'])
                require(record.get('lifecycle', 'open') == 'open', 'run is not open')
                if self.backend == 'github':
                    identity = {'backend': 'github', 'repository': self.repository, 'number': number}
                    require(record.get('tracker') == identity, 'run tracker identity differs')
                else:
                    require(not record.get('tracker') and task.startswith(f'T{number}_')
                            and record.get('source', number) == number, 'run tracker identity differs')
                if record.get('location') == 'current':
                    require(owner and owners.get('integration') == owner, 'current run requires integration ownership')
                root = Path(record['worktree'])
            require(owner and owners.get('task-' + task) == owner, 'run requires task ownership')

        artifacts = workspace.safe_path(root / '.wf/artifacts' / task)
        source = f'issue: {self.repository}#{number}' if self.backend == 'github' else f'backlog: #{number}'
        reports = []
        for name in ('STATUS.md', 'TASKS.md'):
            path = workspace.safe_path(artifacts / name)
            require(path.is_file(), f'exact run artifact missing: {name}')
            report = path.read_text()
            sources = re.findall(r'^Source ((?:issue|backlog): .+)$', report, re.M)
            legacy_tasks = record is None and name == 'TASKS.md' and not sources
            require('<!-- wf-schema: 2 -->' in report.splitlines()
                    and (sources == [source] or legacy_tasks),
                    f'exact run identity missing or conflicting in {name}')
            reports.append(report)
        status, tasks = reports
        phase = re.findall(r'^Phase: (.+)$', status, re.M)
        implementation = re.findall(r'^Implementation started: (.*)$', status, re.M)
        before_implementation = phase in (['discovery'], ['plan']) or (
            phase == ['implement'] and implementation == ['no'])
        message = 'cannot prove that implementation has not started'
        require(before_implementation and implementation in ([], ['no']), message)
        require(not any(os.path.lexists(artifacts / name) for name in ('VERIFY.md', 'REVIEW.md')), message)
        if not implementation:
            require(not re.search(r'^\s*[-*] \[x\]|^\s*(?:Task )?Status: (?:in-progress|implemented|done)\b',
                                  tasks, re.M | re.I), message)

    def prepare_stage(self, number, expected, task, stage):
        require(self.backend == 'local', 'GitHub Issues are canonical; use the GitHub tracker')
        require(stage in ('paused', 'in-progress'), 'unsupported backlog stage transition')
        snapshot = workspace.backlog(argparse.Namespace(action='read', hub=self.project))
        require(snapshot['sha256'] == expected, 'backlog changed; reread and revalidate the task')
        locations = {}
        rows = parse_backlog(snapshot['text'], locations)
        selected = rows['Open'].get(str(number), {})
        prior = selected.get('Stage')
        allowed = ('in-progress', 'paused') if stage == 'paused' else ('paused',)
        require(prior in allowed and str(number) in locations, 'task must be an open, started backlog row')
        slug = selected.get('Slug', '')
        require(re.fullmatch(r'[a-z0-9][a-z0-9-]*', slug), 'task requires its existing backlog slug')
        self.pre_implementation_run(number, task, legacy_slug=slug)
        if stage == 'in-progress':
            depends = selected.get('Depends', '—')
            deps = [] if depends == '—' else [dep.strip() for dep in depends.split(',')]
            require(len(deps) == len(set(deps)) and all(re.fullmatch(r'#[1-9][0-9]*', dep) for dep in deps),
                    'invalid or duplicate backlog dependency')
            for dep in deps:
                require(dep[1:] in rows['Done'], 'dependency is not completed: ' + dep)
        index, column = locations[str(number)]
        lines = snapshot['text'].splitlines(keepends=True)
        before = lines[index]
        cells = re.split(r'(?<!\\)\|', before)
        require(cells[column].strip() == prior, 'ambiguous Stage cell in the selected backlog row')
        cells[column] = cells[column].replace(prior, stage, 1)
        after = '|'.join(cells)
        lines[index] = after
        return {'sha256': expected, 'text': ''.join(lines), 'before': before, 'after': after}

    def pause(self, number, expected, task):
        with self.guard():
            issue = self.fresh(number, expected)
            require(issue['state'] == 'open', 'task is not open')
            labels = label_names(issue)
            require(IN_PROGRESS in labels and AWAITING_PUSH not in labels, 'task must be started and awaiting implementation')
            self.pre_implementation_run(number, task)
            if PAUSED in labels:
                return issue
            self.ready()
            issue = self.fresh(number, expected)
            current = label_names(issue)
            require(IN_PROGRESS in current and AWAITING_PUSH not in current, 'task lifecycle changed before pause')
            if PAUSED in current:
                return issue
            self.labels(number, add=[PAUSED])
            after = self.fresh(number, expected)
            current = label_names(after)
            require({PAUSED, IN_PROGRESS} <= current and AWAITING_PUSH not in current, 'task pause was not verified')
            return after

    def start(self,number,expected,task=None):
        with self.guard():
            self.ready()
            self.owned(number)
            issue=self.fresh(number,expected)
            require(issue['state']=='open','task is not open')
            self.dependencies(number)
            labels = label_names(self.fresh(number, expected))
            if PAUSED in labels:
                require(IN_PROGRESS in labels and AWAITING_PUSH not in labels, 'paused issue has conflicting lifecycle labels')
                self.pre_implementation_run(number, task)
                self.labels(number, remove=[PAUSED])
                after = self.fresh(number, expected)
                require(PAUSED not in label_names(after) and IN_PROGRESS in label_names(after), 'task resume was not verified')
                return after
            self.labels(number,add=[IN_PROGRESS],remove=[AWAITING_PUSH])
            return self.fresh(number,expected)

    def comments(self,number):
        result=[]
        for page in range(1,10001):
            batch=self.request('GET',f'/issues/{number}/comments?per_page=100&page={page}')
            require(isinstance(batch,list),'invalid comments response')
            result+=batch
            if len(batch)<100:return result
        raise Blocked('comment pagination exceeded safety limit')

    def awaiting_push(self,number,expected,commit,target,task=None):
        require(re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',commit),'full result commit required')
        workspace.git(self.project,'check-ref-format','refs/heads/'+target)
        workspace.git(self.project,'merge-base','--is-ancestor',commit,'refs/heads/'+target)
        with self.guard():
            self.ready()
            self.owned(number)
            issue=self.fresh(number,expected)
            require(issue['state']=='open','task is not open')
            state_path=self.control/'state.json'
            selected=None
            if state_path.exists():
                state=json.loads(workspace.safe_path(state_path).read_text())
                records={key:r for key,r in state.get('tasks',{}).items() if r.get('tracker')=={'backend':'github','repository':self.repository,'number':number}}
                candidates={key:r for key,r in records.items() if r.get('result_commit')==commit and r.get('lifecycle')=='closed' and r.get('target')==target}
                if task is not None:
                    require(task in candidates,'selected task run does not prove this integration result')
                    selected=task
                elif records:
                    require(len(candidates)==1,'select exact integrated task run with --task')
                    selected=next(iter(candidates))
            else:require(task is None,'selected task run has no registry')
            record={'repository':self.repository,'number':number,'commit':commit,'target':target,'fingerprint':expected,'state_reason':issue.get('state_reason'),'task':selected,'generation':issue['generation']}
            marker='<!-- wf-result: '+digest(record)+' -->'
            matches=[c for c in self.comments(number) if marker in c.get('body','')]
            require(len(matches)<=1,'duplicate publication records')
            pending=workspace.safe_path(self.operations/('result-'+digest(record)+'.json'))
            if not matches:
                require(not pending.exists(),'result comment outcome unknown; inspect remote before retry')
                self.write_json(pending,record)
                self.request('POST',f'/issues/{number}/comments',{'body':'Local integration complete; awaiting publication.\nResult: https://github.com/'+self.repository+'/commit/'+commit+'\n\n```wf-result\n'+json.dumps(record,sort_keys=True)+'\n```\n'+marker})
            self.labels(number,add=[AWAITING_PUSH],remove=[IN_PROGRESS, PAUSED])
            return self.fresh(number,expected)

    @contextmanager
    def publication_proof(self, target):
        workspace.git(self.project,'check-ref-format','refs/heads/'+target)
        with tempfile.TemporaryDirectory(prefix='wf-publication-') as folder:
            # Environment selectors must not redirect the isolated verification repository.
            env={name:value for name,value in os.environ.items() if not name.startswith('GIT_')}
            env['GIT_TERMINAL_PROMPT']='0'
            subprocess.run(['git','init','--bare',folder],check=True,capture_output=True,env=env)
            def tempgit(*args):return subprocess.run(['git','-C',folder,*args],capture_output=True,text=True,env=env)
            remote='https://github.com/'+self.repository+'.git'
            fetched=tempgit('fetch','--no-tags',remote,'refs/heads/'+target+':refs/heads/verified-target')
            require(fetched.returncode==0,'cannot verify remote target; issue remains open')
            def verify(commit):
                proof = tempgit('merge-base', '--is-ancestor', commit, 'refs/heads/verified-target')
                require(proof.returncode == 0, 'result commit is not in the remote target')
            yield verify

    def complete(self, number, expected):
        require(expected, 'expected fingerprint required')
        return self._complete(number, expected)

    def reconcile(self, target, number=None, expected=None):
        require((number is None) == (expected is None), 'supply both issue number and expected fingerprint')
        require(self.backend == 'github', 'publication requires GitHub Issues')
        pending = {v['number'] for v in self.all_issues()
                   if {'wf', AWAITING_PUSH} <= label_names(v)}
        result = {'target': target, 'completed': [], 'blocked': {}, 'skipped': []}
        if number is not None and number not in pending:
            try:
                selected = self.get(number)
                require(selected['state'] == 'closed' and selected.get('state_reason') == 'completed',
                        'selected issue is not awaiting publication or completed')
            except TRACKER_ERRORS as error:
                result['blocked'][number] = str(error)
        with self.publication_proof(target) as verify:
            for candidate in sorted(pending):
                try:
                    issue = self._complete(candidate, expected if candidate == number else None, target, verify)
                    result['skipped' if issue is None else 'completed'].append(candidate)
                except TRACKER_ERRORS as error:
                    result['blocked'][candidate] = str(error)
        try:
            result['overview'] = self.refresh()
        except TRACKER_ERRORS as error:
            result['overview_error'] = str(error)
        return result

    def _complete(self,number,expected,target=None,verify=None):
        with self.guard():
            self.ready()
            self.owned(number)
            issue=self.get(number)
            if issue['state']=='closed':
                require(issue.get('state_reason')=='completed','issue was closed without completion')
            elif expected is not None:
                require(issue['fingerprint']==expected,'task changed; reread and verify')
            if target is not None:
                require('wf' in label_names(issue) and AWAITING_PUSH in label_names(issue),
                        'issue is no longer awaiting publication')
            records=[]
            for comment in self.comments(number):
                for raw in re.findall(r'```wf-result\n(.*?)\n```',comment.get('body',''),re.S):
                    record=json.loads(raw)
                    require(isinstance(record,dict),'invalid publication record')
                    if record.get('repository')==self.repository and record.get('number')==number:
                        records.append(record)
            require(bool(records),'no verified local integration record')
            record=records[-1]
            pending=workspace.safe_path(self.operations/('result-'+digest(record)+'.json'))
            require(pending.exists() and json.loads(pending.read_text())==record,'missing local publication provenance')
            if record.get('task') is not None:
                state_path=workspace.safe_path(self.control/'state.json')
                require(state_path.exists(),'registered publication provenance missing')
                registered=json.loads(state_path.read_text()).get('tasks',{}).get(record['task'],{})
                require(registered.get('tracker')=={'backend':'github','repository':self.repository,'number':number} and registered.get('lifecycle')=='closed' and registered.get('result_commit')==record['commit'] and registered.get('target')==record['target'],'registered publication run no longer matches')
            if target is not None:
                if record['target'] != target:
                    require(expected is None, 'selected result has a different target')
                    return None
                require(record.get('task'), 'missing exact registered task run')
                if expected is None:
                    expected = record['fingerprint']
            require(record['fingerprint']==expected and record.get('generation')==issue['generation'],'requirements or reopen generation changed after local integration')
            # Compare requirements independent of closed/open lifecycle state on retry.
            original=dict(issue,state='open',state_reason=record.get('state_reason'))
            require(normalized(original,generation=issue['generation'])['fingerprint']==record['fingerprint'],'requirements changed after integration')
            if verify is None:
                with self.publication_proof(record['target']) as check:
                    check(record['commit'])
            else:
                verify(record['commit'])
            current=self.get(number)
            require(current['title']==issue['title'] and current['body']==issue['body'] and current['state']==issue['state'] and current.get('state_reason')==issue.get('state_reason') and current['generation']==issue['generation'],'task changed during remote verification')
            if target is not None:
                require({'wf', AWAITING_PUSH} <= label_names(current), 'publication labels changed during verification')
            if issue['state']!='closed':self.request('PATCH',f'/issues/{number}',{'state':'closed','state_reason':'completed'})
            self.labels(number,remove=[IN_PROGRESS, PAUSED, AWAITING_PUSH])
            after=self.get(number)
            require(after['state']=='closed' and after.get('state_reason')=='completed','close did not complete')
            require(after['title']==issue['title'] and after['body']==issue['body'] and after['generation']==issue['generation'],'publication conflict: requirements or reopen generation changed during closure; preserve remote state')
            return after

    def render(self,issues):
        lines=[MARKER,'# Backlog','',f'Source: https://github.com/{self.repository}/issues',f'Updated: {datetime.now(timezone.utc).isoformat()}','Generated by WF. Do not edit rows manually. Refresh: `$wf backlog refresh`.','']
        def cell(value):return str(value).replace('|','\\|').replace('\n',' ')
        lines += ['## Open','','| # | State | Task | Priority | Depends | Slug |','|---|---|---|---|---|---|']
        for v in sorted(issues,key=lambda x:x['number']):
            if v['state']!='open':continue
            labels = label_names(v)
            phase = v.get('state_reason') or 'open'
            if AWAITING_PUSH in labels:
                phase = 'awaiting-push'
            elif PAUSED in labels:
                phase = 'paused'
            elif IN_PROGRESS in labels:
                phase = 'in-progress'
            priority=next((x.split(':',1)[1] for x in sorted(labels) if x.startswith('priority:')),'—')
            deps=', '.join(f'[#'+d.split(':')[1]+f'](https://github.com/{self.repository}/issues/'+d.split(':')[1]+')' if d.startswith('issue:') else '`'+d+'`' for d in v['metadata'].get('depends',[])) or '—'
            lines.append('| '+ ' | '.join([f"[#{v['number']}](https://github.com/{self.repository}/issues/{v['number']})",cell(phase),cell(v['title']),cell(priority),deps,cell(v['metadata'].get('slug') or '—')])+' |')
        lines.append('')
        return '\n'.join(lines)

    def refresh(self):
        require(self.backend=='github','local backlog is already authoritative; no refresh required')
        with self.guard():
            issues=[issue_with_metadata(v) for v in self.all_issues() if 'wf' in label_names(v)]
            if self.view.exists():require(self.view.read_text().startswith(MARKER),'existing local backlog requires explicit migration')
            self.view.parent.mkdir(exist_ok=True)
            workspace.atomic_bytes(self.view,self.render(issues).encode(),self.view.stat().st_mode & 0o777 if self.view.exists() else 0o644)
            return {'repository':self.repository,'open':sum(v['state']=='open' for v in issues),'closed':sum(v['state']=='closed' for v in issues),'path':str(self.view)}

    def source_rows(self,proof):
        require(re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',proof.get('source_commit','')) and proof.get('source_path')=='docs/BACKLOG.md','invalid migration source')
        env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
        blob=subprocess.check_output(['git','-C',str(self.project),'show',proof['source_commit']+':'+proof['source_path']],env=env)
        text=blob.decode('utf-8')
        require('source_text' not in proof or text==proof['source_text'],'migration source differs from pinned Git blob')
        rows=parse_backlog(text)
        require('rows' not in proof or rows==proof['rows'],'migration rows differ from pinned Git source')
        return text,rows

    def legacy_dependencies(self,rows):
        result={}
        for number,row in rows['Open'].items():
            deps=row.get('Depends','—')
            values=[]
            for dep in ([] if deps in ('','—') else deps.split(',')):
                dep=dep.strip().removeprefix('#')
                if not dep.isdigit():
                    matches=[n for n,r in rows['Done'].items() if r.get('Slug')==dep]
                    require(len(matches)==1,'unresolved legacy dependency '+dep)
                    dep=matches[0]
                require(dep in rows['Open'] or dep in rows['Done'],'missing dependency '+dep)
                require(dep not in values,'duplicate legacy dependency '+dep)
                values.append(dep)
            result[number]=values
        def visit(n,seen):
            require(n not in seen,'legacy dependency cycle')
            for dep in result[n]:
                if dep in result:visit(dep,seen|{n})
        for n in result:visit(n,set())
        return result

    def migration_task(self,old,row,rows,mapping=None,deps=()):
        def remap(match):
            n=match[1]
            return '#'+str(mapping[n]) if n in mapping else '`legacy backlog #'+n+'`' if n in rows['Done'] else match[0]
        context=row.get('Context','')
        next_step=row.get('Suggested next step','')
        if mapping is not None:
            context=re.sub(r'(?<![\w/])#([1-9][0-9]*)\b',remap,context)
            next_step=re.sub(r'(?<![\w/])#([1-9][0-9]*)\b',remap,next_step)
        meta={'slug':row.get('Slug','—') if row.get('Slug')!='—' else '', 'depends':list(deps),'source':row.get('Source','user'),'date':row.get('Добавлено',''),'context':context,'next_step':next_step,'legacy_id':int(old)}
        description=row['Описание']+'\n\n## Context\n'+context+'\n\n## Next step\n'+next_step
        if mapping is not None:description+='\n\n## Dependencies\n'+(', '.join('#'+d.split(':')[1] if d.startswith('issue:') else '`'+d+'`' for d in deps) or 'None')
        body=task_body(description+'\n\nLegacy backlog ID: `'+old+'`\n',meta)
        metadata(body)
        require(bool(row['Описание'].strip()),'empty legacy title')
        require(row.get('Приоритет','P2') in ('P0','P1','P2'),'invalid legacy priority')
        return body

    def migration_mapping(self,proof,rows,complete=False):
        mapping=proof.get('mapping',{})
        require(isinstance(mapping,dict) and set(mapping)<=set(rows['Open']),'invalid migration mapping')
        require(all(type(v) is int and v>0 for v in mapping.values()) and len(set(mapping.values()))==len(mapping),'invalid/duplicate migration issue numbers')
        if complete:require(set(mapping)==set(rows['Open']),'incomplete saved migration mapping')
        for old,number in mapping.items():
            issue=self.get(number)
            operation='migration-'+proof['source_commit'][:16]+'-'+old
            marker='<!-- wf-operation: '+operation+' -->'
            require(issue['number']==number and issue['body'].count(marker)==1 and issue['metadata'].get('legacy_id')==int(old),'migration origin mapping cannot be proved')
            receipt=workspace.safe_path(self.operations/(operation+'.json'))
            if receipt.exists():
                saved=json.loads(receipt.read_text())
                intended=digest({'repository':self.repository,'title':rows['Open'][old]['Описание'],'body':self.migration_task(old,rows['Open'][old],rows)})
                require(saved.get('intended')==intended and saved.get('number',number)==number,'migration creation receipt differs from pinned source')
        return mapping

    def completed_migration(self,proof):
        _,rows=self.source_rows(proof)
        deps=self.legacy_dependencies(rows)
        needed={n:rows['Done'][n] for values in deps.values() for n in values if n in rows['Done']}
        require(proof.get('legacy_done')==needed,'saved legacy completion proof differs from source')
        mapping=self.migration_mapping(proof,rows,complete=True)
        return {'mapping':mapping,'repository':self.repository,'source_commit':proof['source_commit'],'phase':'complete'}

    def migrate(self):
        require(self.backend=='github','only GitHub backlogs need migration')
        portable=self.config.get('migration',{})
        if portable.get('phase')=='complete':return self.completed_migration(portable)
        journal=workspace.safe_path(self.project/'.wf/operations/tracker-migration.json')
        if journal.exists():
            saved=json.loads(journal.read_text())
            require(saved.get('repository')==self.repository,'migration repository differs')
            if saved.get('phase')=='complete':return self.completed_migration(saved)
        with self.guard() as root:
            if journal.exists():
                data=json.loads(journal.read_text())
                require(data.get('repository')==self.repository,'migration repository differs')
                _,rows=self.source_rows(data)
                if data.get('phase')=='complete':return self.completed_migration(data)
            else:
                require(self.view.exists() and not self.view.read_text().startswith(MARKER),'no legacy backlog to migrate')
                source=workspace.git(self.project,'rev-parse','HEAD')
                data={'repository':self.repository,'source_commit':source,'source_path':'docs/BACKLOG.md','source_text':self.view.read_text(),'mapping':{},'legacy_done':{},'phase':'creating'}
                _,rows=self.source_rows(data)
                data['rows']=rows
            require(not any(r.get('Stage') in ('in-progress', 'paused') for r in rows['Open'].values()),'active backlog task blocks renumbering')
            require(all(r.get('Stage')=='—' for r in rows['Open'].values()),'invalid legacy backlog stage; expected — before migration')
            registry=self.control/'state.json'
            def idle():
                if registry.exists():
                    state=json.loads(workspace.safe_path(registry).read_text())
                    require(not state.get('owners') and not any(r.get('lifecycle')!='closed' for r in state.get('tasks',{}).values()),'active registry ownership/task blocks migration')
            idle()
            require(not self.view.exists() or self.view.read_text()==data['source_text'] or self.view.read_text().startswith(MARKER),'source backlog changed during migration')
            dependencies=self.legacy_dependencies(rows)
            for old,row in rows['Open'].items():self.migration_task(old,row,rows)
            self.migration_mapping(data,rows)
            # Publish the task-start barrier only after the complete source validates.
            journal.parent.mkdir(parents=True,exist_ok=True)
            self.write_json(journal,data)
            for old,row in rows['Open'].items():
                body=self.migration_task(old,row,rows)
                operation='migration-'+data['source_commit'][:16]+'-'+old
                issue=self._create(row['Описание'],body,operation,root)
                if old in data['mapping']:require(data['mapping'][old]==issue['number'],'migration mapping conflict')
                data['mapping'][old]=issue['number'];self.write_json(journal,data)
            for old,row in rows['Open'].items():
                number=data['mapping'][old]
                issue=self.get(number)
                require(issue['title']==row['Описание'],'migrated title edited; preserve user changes')
                deps=[]
                for dep in dependencies[old]:
                    if dep in rows['Open']:deps.append('issue:'+str(data['mapping'][dep]))
                    else:deps.append('legacy:'+dep);data['legacy_done'][dep]=rows['Done'][dep]
                marker='<!-- wf-operation: migration-'+data['source_commit'][:16]+'-'+old+' -->'
                desired=self.migration_task(old,row,rows,data['mapping'],deps).rstrip()+'\n\n'+marker+'\n'
                original=self.migration_task(old,row,rows).rstrip()+'\n\n'+marker+'\n'
                prior=data.get('updated-'+old)
                require(prior is None or prior==desired,'saved migration update differs from pinned source')
                if issue['body']!=desired:
                    require(prior is None and issue['body']==original,'migration issue edited; preserve user changes')
                    self.request('PATCH',f'/issues/{number}',{'body':desired})
                require(self.get(number)['body']==desired,'migration issue update not verified')
                data['updated-'+old]=desired;self.write_json(journal,data)
                self.labels(number,add=['priority:'+row.get('Приоритет','P2')])
            idle()
            self.source_rows(data)
            require(self.view.read_text()==data['source_text'] or self.view.read_text().startswith(MARKER),'source backlog changed during migration')
            self.migration_mapping(data,rows,complete=True)
            issues=self.list()
            self.view.parent.mkdir(exist_ok=True)
            workspace.atomic_bytes(self.view,self.render(issues).encode(),self.view.stat().st_mode & 0o777)
            binding={'schema':1,'backend':'github','repository':self.repository,'migration':{k:data[k] for k in ('source_commit','source_path','mapping','legacy_done')}}
            binding['migration']['phase']='complete'
            self.write_json(self.project/'.wf-tracker.json',binding)
            self.config=binding
            data['phase']='complete';self.write_json(journal,data)
            return {'mapping':data['mapping'],'repository':self.repository,'source_commit':data['source_commit'],'phase':data['phase']}


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',required=True);p.add_argument('--repository')
    commands=p.add_subparsers(dest='command',required=True)
    batch = commands.add_parser('reconcile')
    batch.add_argument('--target', required=True)
    batch.add_argument('--number', type=int)
    batch.add_argument('--expected')
    for name in ('detect','refresh','migrate'):commands.add_parser(name)
    listing = commands.add_parser('list')
    listing.add_argument('--overview', action='store_true',
                         help='read-only display without issue generation or fingerprint')
    for name in ('get','blockers','create','adopt','update','start','pause','prepare-stage','awaiting-push','complete'):
        c=commands.add_parser(name)
        if name=='create':c.add_argument('--title',required=True);c.add_argument('--body-file',required=True);c.add_argument('--operation',required=True)
        else:c.add_argument('--number',type=int,required=True)
        if name in ('adopt','update','start','pause','prepare-stage','awaiting-push','complete'):c.add_argument('--expected',required=True)
        if name in ('start','pause','prepare-stage'):c.add_argument('--task',required=name!='start')
        if name=='prepare-stage':c.add_argument('--stage',choices=('paused','in-progress'),required=True)
        if name=='get':c.add_argument('--raw',action='store_true')
        if name=='adopt':c.add_argument('--metadata-file',required=True)
        if name=='update':c.add_argument('--title');c.add_argument('--body-file')
        if name=='awaiting-push':c.add_argument('--commit',required=True);c.add_argument('--target',required=True);c.add_argument('--task')
    return p


def main():
    args=parser().parse_args()
    try:
        t=Tracker(args.project,args.repository)
        if args.command=='detect':result={'backend':t.backend,'repository':t.repository,'project':str(t.project),'migration_required':t.migration_required}
        elif args.command=='list':result=t.list(overview=args.overview)
        elif args.command in ('refresh','migrate'):result=getattr(t,args.command)()
        elif args.command=='get':result=t.get(args.number,args.raw)
        elif args.command=='blockers':result=t.blockers(args.number)
        elif args.command=='adopt':result=t.adopt(args.number,args.expected,json.loads(workspace.safe_path(args.metadata_file).read_text()))
        elif args.command=='create':result=t.create(args.title,workspace.safe_path(args.body_file).read_text(),args.operation)
        elif args.command=='update':result=t.update(args.number,args.expected,args.title,workspace.safe_path(args.body_file).read_text() if args.body_file else None)
        elif args.command=='start':result=t.start(args.number,args.expected,args.task)
        elif args.command=='pause':result=t.pause(args.number,args.expected,args.task)
        elif args.command=='prepare-stage':result=t.prepare_stage(args.number,args.expected,args.task,args.stage)
        elif args.command=='awaiting-push':result=t.awaiting_push(args.number,args.expected,args.commit,args.target,args.task)
        elif args.command=='reconcile':result=t.reconcile(args.target,args.number,args.expected)
        else:result=t.complete(args.number,args.expected)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        if args.command == 'reconcile' and (result['blocked'] or 'overview_error' in result):
            return 2
    except TRACKER_ERRORS as error:
        print('WF tracker blocked: '+str(error),file=sys.stderr);return 2
    return 0


if __name__=='__main__':sys.exit(main())
