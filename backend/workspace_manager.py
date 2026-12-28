"""Local Git capabilities, retained task worktrees and snapshot-bound contribution review."""
import asyncio
import ast
import difflib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from .database import connect, utcnow
from .git_runner import GitRunner
from .project_context import require_project
from .safe_files import MAX_FILE, MAX_FILES, MAX_TOTAL, SafeFiles, editable, no_links, relative_path, unsafe, version


class RepositoryInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    path: str = Field(min_length=1, max_length=500)
    base_branch: str | None = Field(default=None, max_length=100)
    authorize: StrictBool


class FileChange(BaseModel):
    model_config = ConfigDict(extra='forbid')
    path: str = Field(min_length=1, max_length=220)
    action: str = Field(default='write', pattern='^(write|delete)$')
    content: str = Field(default='', max_length=131072)

    @field_validator('path')
    @classmethod
    def validate_path(cls, value):
        editable(value)
        return value


class FileEdit(BaseModel):
    model_config = ConfigDict(extra='forbid')
    content: str = Field(max_length=131072)
    expected_version: str = Field(min_length=1, max_length=64)


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source_head: str = Field(pattern=r'^[0-9a-f]{40,64}$')
    target_head: str = Field(pattern=r'^[0-9a-f]{40,64}$')
    note: str = Field(default='', max_length=2000)


def object_id(value):
    if not re.fullmatch('[0-9a-f]{40,64}', value):
        raise HTTPException(409, 'Git returned an invalid object identifier')
    return value


class WorkspaceManager:
    def __init__(self, database, bus, authorized_roots):
        self.database, self.bus = database, bus
        self.storage = no_links(Path(database).parent / 'workspace-state')
        self.storage.mkdir(parents=True, exist_ok=True)
        self.hooks = self.storage / 'empty-hooks'
        self.hooks.mkdir(exist_ok=True)
        self.worktrees = self.storage / 'worktrees'
        self.worktrees.mkdir(exist_ok=True)
        self.demo_root = self.storage / 'demo-repositories'
        self.demo_root.mkdir(exist_ok=True)
        self.roots = [no_links(root) for root in [*authorized_roots, self.demo_root]]
        self.git = GitRunner(self.hooks)
        self.locks = {}

    def lock(self, identity):
        return self.locks.setdefault(str(identity), asyncio.Lock())

    async def notify(self):
        await self.bus.publish({'type': 'workspace.changed', 'simulated': True})

    def repository(self, repository_id):
        with connect(self.database) as db:
            row = db.execute('SELECT * FROM repositories WHERE id=?', (repository_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Authorized repository not found')
        return dict(row)

    def workspace(self, workspace_id):
        with connect(self.database) as db:
            row = db.execute('SELECT * FROM workspaces WHERE id=?', (workspace_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Workspace not found')
        result = dict(row)
        expected = self.worktrees / workspace_id
        if Path(result['path']) != expected:
            raise HTTPException(403, 'Workspace ownership path does not match its registration')
        return result

    def validate_repository_path(self, value):
        path = Path(value)
        if not path.is_absolute() or '..' in path.parts or str(path).startswith(('\\\\', '//')):
            raise HTTPException(403, 'Repository must be an absolute local path without traversal or UNC networking')
        path = no_links(path)
        if not any(path.is_relative_to(root) for root in self.roots):
            raise HTTPException(403, 'Repository is outside the startup-authorized roots; restart with -RepositoryRoot for its authorized parent')
        if not path.is_dir() or not (path / '.git').is_dir():
            raise HTTPException(422, 'Select a primary non-bare Git repository with a .git directory')
        self.metadata(path)
        return path

    def metadata(self, path):
        no_links(path)
        no_links(self.hooks)
        if any(self.hooks.iterdir()):
            raise HTTPException(403, 'The managed empty Git hooks directory must remain empty')
        admin = path / '.git'
        no_links(admin)
        count = 0
        for directory, folders, files in os.walk(admin, followlinks=False):
            for name in [*folders, *files]:
                entry = Path(directory) / name
                try:
                    info = entry.lstat()
                except FileNotFoundError:
                    # Concurrent Git plumbing atomically renames/removes lock/object temp files.
                    # A vanished entry cannot be followed; inspect every entry still present.
                    continue
                if unsafe(info) or (stat.S_ISREG(info.st_mode) and info.st_nlink != 1):
                    raise HTTPException(403, 'Symlinked, reparse-point or hardlinked Git metadata is unsupported')
                count += 1
                if count > 30000:
                    raise HTTPException(413, 'Repository Git metadata exceeds the 30000-entry safety limit')
                if name == 'alternates' or (name == 'commondir' and entry.parent == admin):
                    raise HTTPException(403, 'External Git object stores and linked primary repositories are unsupported')
                if name == 'commondir' and (entry.parent / entry.read_text(encoding='utf-8').strip()).resolve() != admin:
                    raise HTTPException(403, 'Worktree common directory points outside the authorized repository')
                if name in ('config', 'config.worktree'):
                    if info.st_size > 65536:
                        raise HTTPException(403, 'Git configuration is too large for safe inspection')
                    text = entry.read_text(encoding='utf-8', errors='replace')
                    if re.search(r'(?im)^\s*\[\s*(include|includeif|filter|submodule)\b', text) or re.search(r'(?im)(?:^|\])\s*(driver|default|command|textconv|worktree|attributesfile|excludesfile)\s*=', text):
                        raise HTTPException(403, 'Git config includes, filters, custom drivers and alternate worktree paths are unsupported')
                if name == 'attributes':
                    self.attributes(entry.read_bytes())

    def attributes(self, data):
        if re.search(rb'(^|\s)(filter|merge|diff)=', data):
            raise HTTPException(403, 'Custom Git filter, merge or diff attributes are unsupported')

    async def tree(self, repo, commit):
        commit = object_id(commit)
        self.validate_repository_path(repo['path'])
        data = (await self.git.run(repo['path'], 'ls-tree', '-rlz', '--full-tree', commit))[1]
        entries, names, total = {}, set(), 0
        for record in data.split(b'\0'):
            if not record:
                continue
            metadata, raw_name = record.split(b'\t', 1)
            mode, kind, blob, size = metadata.decode('ascii').split()
            try:
                name = raw_name.decode('utf-8')
            except UnicodeDecodeError:
                raise HTTPException(403, 'Non-UTF-8 Git paths are unsupported')
            relative_path(name)
            if name.casefold() in names or kind != 'blob' or mode not in ('100644', '100755'):
                raise HTTPException(403, 'Symlink/submodule entries or case-colliding Git paths are unsupported')
            names.add(name.casefold())
            size = int(size)
            total += size
            if size > MAX_FILE or total > MAX_TOTAL or len(names) > MAX_FILES:
                raise HTTPException(413, 'Repository exceeds the 1 MiB/file, 2048-file or 32 MiB tree limits')
            entries[name] = {'mode': mode, 'oid': blob, 'size': size}
        if entries:
            packed = (await self.git.run(repo['path'], 'cat-file', '--batch', input=('\n'.join(entry['oid'] for entry in entries.values()) + '\n').encode()))[1]
            offset = 0
            for name, entry in entries.items():
                end = packed.index(b'\n', offset)
                header = packed[offset:end].decode().split()
                if header != [entry['oid'], 'blob', str(entry['size'])]:
                    raise HTTPException(409, 'Git blob changed during bounded tree inspection')
                offset = end + 1
                entry['data'] = packed[offset:offset + entry['size']]
                offset += entry['size'] + 1
                if Path(name).name == '.gitattributes':
                    self.attributes(entry['data'])
        return entries

    async def head(self, repo, branch):
        return object_id(await self.git.text(repo['path'], 'rev-parse', '--verify', f'refs/heads/{branch}^{{commit}}'))

    async def authorize(self, project_id, value: RepositoryInput, is_demo=False):
        if value.authorize is not True:
            raise HTTPException(403, 'Explicit repository authorization is required')
        path = self.validate_repository_path(value.path)
        async with self.lock(path):
            availability = await self.git.available()
            if not availability['available']:
                raise HTTPException(503, availability['error'])
            actual = Path(await self.git.text(path, 'rev-parse', '--show-toplevel')).absolute()
            if actual != path:
                raise HTTPException(403, 'Select the exact primary Git repository root')
            branch = value.base_branch or await self.git.text(path, 'symbolic-ref', '--quiet', '--short', 'HEAD')
            await self.git.text(path, 'check-ref-format', f'refs/heads/{branch}')
            repository_id = str(uuid4())
            integration = f'codeflux/integration/{repository_id}'
            repo = dict(id=repository_id, project_id=project_id, path=str(path), git_dir=str(path / '.git'), base_branch=branch, integration_branch=integration, is_demo=int(is_demo), created_at=utcnow())
            with connect(self.database) as db:
                require_project(db, project_id)
                if db.execute('SELECT 1 FROM repositories WHERE project_id=?', (project_id,)).fetchone():
                    raise HTTPException(409, 'This project already has an authorized repository; existing workspaces are retained')
            repo['initial_head'] = await self.head(repo, branch)
            await self.tree(repo, repo['initial_head'])
            await self.git.text(path, 'update-ref', f'refs/heads/{integration}', repo['initial_head'], '0' * len(repo['initial_head']))
            with connect(self.database) as db:
                db.execute('''INSERT INTO repositories (id,project_id,path,git_dir,base_branch,integration_branch,initial_head,is_demo,created_at)
                           VALUES (:id,:project_id,:path,:git_dir,:base_branch,:integration_branch,:initial_head,:is_demo,:created_at)''', repo)
            await self.notify()
            return {**repo, 'target_head': repo['initial_head']}

    def bound(self, workspace_id):
        return WorkspaceSession(self, workspace_id)

    async def create(self, task):
        if not task['project_id']:
            return None
        with connect(self.database) as db:
            record = db.execute('SELECT id FROM repositories WHERE project_id=?', (task['project_id'],)).fetchone()
        if record is None:
            return None
        repo = self.repository(record['id'])
        async with self.lock(repo['path']):
            with connect(self.database) as db:
                existing = db.execute('SELECT id FROM workspaces WHERE task_id=? AND attempt=?', (task['id'], task['attempts'])).fetchone()
            if existing:
                return self.bound(existing['id'])
            self.validate_repository_path(repo['path'])
            base = await self.head(repo, repo['integration_branch'])
            entries = await self.tree(repo, base)
            identity, timestamp = str(uuid4()), utcnow()
            path = self.worktrees / identity
            branch = f'codeflux/t/{identity.replace("-", "")}'
            with connect(self.database) as db:
                db.execute('INSERT INTO workspaces VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                           (identity, repo['id'], task['id'], task['agent_id'], task['attempts'], str(path), branch, base, base, 'creating', None, timestamp, timestamp))
            try:
                await self.git.text(repo['path'], 'worktree', 'add', '--no-checkout', '-b', branch, str(path), base)
                files = SafeFiles(path)
                for name, entry in entries.items():
                    # Initial checkout uses raw blobs, never repository clean/smudge filters.
                    with files.parent(name, create=True) as (directory, descriptor, leaf):
                        fd = files._open(directory, descriptor, leaf, os.O_RDWR | os.O_CREAT | os.O_EXCL)
                        with os.fdopen(fd, 'wb') as file:
                            file.write(entry['data'])
                        if os.name != 'nt':
                            os.chmod(directory / leaf, 0o755 if entry['mode'] == '100755' else 0o644)
                await self.git.text(path, 'read-tree', base)
                with connect(self.database) as db:
                    db.execute("UPDATE workspaces SET status='ready',updated_at=? WHERE id=?", (utcnow(), identity))
            except BaseException as error:
                with connect(self.database) as db:
                    db.execute("UPDATE workspaces SET status='retained',error=?,updated_at=? WHERE id=?", (str(error), utcnow(), identity))
                raise
        await self.notify()
        return self.bound(identity)

    async def validate_workspace(self, workspace):
        repo = self.repository(workspace['repository_id'])
        self.validate_repository_path(repo['path'])
        no_links(workspace['path'])
        marker = Path(workspace['path']) / '.git'
        if not marker.is_file() or unsafe(marker.lstat()):
            raise HTTPException(403, 'Registered worktree Git marker is missing or unsafe')
        admin = marker.read_text(encoding='utf-8').strip()
        if not admin.startswith('gitdir: '):
            raise HTTPException(403, 'Invalid worktree marker')
        directory = no_links(Path(admin[8:]))
        if not directory.is_relative_to(Path(repo['git_dir']) / 'worktrees'):
            raise HTTPException(403, 'Worktree belongs to a different repository')
        backref = (directory / 'gitdir').read_text(encoding='utf-8').strip()
        if Path(backref).absolute() != marker.absolute():
            raise HTTPException(403, 'Worktree ownership back-reference does not match')
        current = await self.git.text(workspace['path'], 'symbolic-ref', 'HEAD')
        if current != f'refs/heads/{workspace["branch"]}':
            raise HTTPException(409, 'Assigned workspace branch changed outside Codeflux')
        return repo

    async def snapshot(self, workspace_id):
        workspace = self.workspace(workspace_id)
        repo = await self.validate_workspace(workspace)
        head = await self.head(repo, workspace['branch'])
        baseline = await self.tree(repo, head)
        actual = await self.files_snapshot(workspace, baseline)
        changes = []
        for path in sorted(set(baseline) | set(actual)):
            before, after = baseline.get(path, {}).get('data'), actual.get(path)
            if before == after:
                continue
            changes.append({'path': path, 'status': 'added' if before is None else 'deleted' if after is None else 'modified', 'version': version(after)})
        return {**workspace, 'head': head, 'changes': changes, 'files': [{'path': name, 'size': len(data or b'')} for name, data in actual.items()]}

    async def files_snapshot(self, workspace, baseline):
        actual = SafeFiles(workspace['path']).snapshot()
        if actual:
            ignored = (await self.git.run(workspace['path'], 'check-ignore', '--no-index', '-z', '--stdin', input=b'\0'.join(name.encode('utf-8') for name in actual) + b'\0', allowed=(0, 1)))[1]
            for name in ignored.split(b'\0'):
                if name:
                    decoded = name.decode('utf-8')
                    if decoded not in baseline:
                        actual.pop(decoded, None)
        return actual

    async def read(self, workspace_id, name):
        workspace = self.workspace(workspace_id)
        await self.validate_workspace(workspace)
        data = SafeFiles(workspace['path']).read(name)
        try:
            content = data.decode('utf-8') if data is not None else ''
            binary = '\x00' in content
        except UnicodeDecodeError:
            content, binary = '', True
        return {'path': name, 'content': '' if binary else content, 'binary': binary, 'exists': data is not None, 'version': version(data)}

    async def edit(self, workspace_id, name, content, expected, delete=False):
        async with self.lock(workspace_id):
            workspace = self.workspace(workspace_id)
            await self.validate_workspace(workspace)
            with connect(self.database) as db:
                if db.execute("SELECT 1 FROM contributions WHERE workspace_id=? AND status IN ('pending','approved','merging','merged','stale','conflict')", (workspace_id,)).fetchone():
                    raise HTTPException(409, 'Submitted contributions are read-only; reject the contribution before editing')
            files = SafeFiles(workspace['path'])
            if delete:
                files.delete(name, expected)
            else:
                files.write(name, content.encode('utf-8'), expected)
        await self.notify()
        return await self.read(workspace_id, name)

    def diff_text(self, before, after, name):
        try:
            if b'\0' in (before or b'') + (after or b''):
                return 'Binary files differ'
            old, new = (before or b'').decode('utf-8'), (after or b'').decode('utf-8')
            return ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile=f'a/{name}', tofile=f'b/{name}'))[:100000]
        except UnicodeDecodeError:
            return 'Binary files differ'

    async def diff(self, workspace_id, name):
        relative_path(name)
        workspace = self.workspace(workspace_id)
        repo = await self.validate_workspace(workspace)
        head = await self.head(repo, workspace['branch'])
        baseline = await self.tree(repo, head)
        actual = SafeFiles(workspace['path']).read(name)
        return {'path': name, 'diff': self.diff_text(baseline.get(name, {}).get('data'), actual, name)}

    async def commit(self, workspace_id, message):
        async with self.lock(workspace_id):
            workspace = self.workspace(workspace_id)
            repo = await self.validate_workspace(workspace)
            with connect(self.database) as db:
                if db.execute("SELECT 1 FROM contributions WHERE workspace_id=? AND status IN ('pending','approved','merging','merged','stale','conflict')", (workspace_id,)).fetchone():
                    raise HTTPException(409, 'This workspace has a submitted contribution and cannot be recommitted')
            parent = await self.head(repo, workspace['branch'])
            if parent != workspace['head']:
                raise HTTPException(409, 'Workspace branch moved outside Codeflux; inspect it before committing')
            baseline = await self.tree(repo, parent)
            actual = await self.files_snapshot(workspace, baseline)
            if all(baseline.get(name, {}).get('data') == actual.get(name) for name in set(baseline) | set(actual)):
                raise HTTPException(409, 'No file changes to commit')
            index = self.storage / f'index-{uuid4().hex}'
            environment = {'GIT_INDEX_FILE': str(index)}
            try:
                await self.git.text(workspace['path'], 'read-tree', '--empty', env=environment)
                changed = [name for name, data in actual.items() if baseline.get(name, {}).get('data') != data]
                blobs = {name: entry['oid'] for name, entry in baseline.items() if name in actual and name not in changed}
                with tempfile.TemporaryDirectory(prefix='objects-', dir=self.storage) as temporary:
                    sources = []
                    for number, name in enumerate(changed):
                        editable(name)
                        target = Path(temporary) / str(number)
                        target.write_bytes(actual[name])
                        sources.append(json.dumps(target.as_posix(), ensure_ascii=False))
                    if sources:
                        identifiers = (await self.git.text(workspace['path'], 'hash-object', '-w', '--no-filters', '--stdin-paths', input=('\n'.join(sources) + '\n').encode('utf-8'))).splitlines()
                        if len(identifiers) != len(changed):
                            raise HTTPException(409, 'Git did not hash the complete captured file snapshot')
                        blobs.update(zip(changed, map(object_id, identifiers)))
                records = [f'{baseline.get(name, {}).get("mode", "100644")} {blobs[name]}\t{name}'.encode('utf-8') for name in actual]
                if records:
                    await self.git.text(workspace['path'], 'update-index', '-z', '--index-info', input=b'\0'.join(records) + b'\0', env=environment)
                for name in set(baseline) - set(actual):
                    editable(name)
                tree = object_id(await self.git.text(workspace['path'], 'write-tree', env=environment))
                with connect(self.database) as db:
                    agent = db.execute('SELECT name,provider FROM agents WHERE id=?', (workspace['agent_id'],)).fetchone()
                author = re.sub(r'[\r\n<>]', ' ', agent['name']).strip()
                identity = {'GIT_AUTHOR_NAME': f'{author} ({agent["provider"]})', 'GIT_AUTHOR_EMAIL': f'{workspace["agent_id"]}@codeflux.invalid', 'GIT_COMMITTER_NAME': 'Codeflux local contribution', 'GIT_COMMITTER_EMAIL': 'simulation@codeflux.invalid'}
                commit = object_id(await self.git.text(workspace['path'], 'commit-tree', tree, '-p', parent, input=message.encode('utf-8'), env=identity))
                await self.git.text(repo['path'], 'update-ref', f'refs/heads/{workspace["branch"]}', commit, parent)
                await self.git.text(workspace['path'], 'read-tree', commit)
                with connect(self.database) as db:
                    db.execute("UPDATE workspaces SET head=?,status='committed',updated_at=? WHERE id=?", (commit, utcnow(), workspace_id))
            finally:
                if index.exists():
                    index.unlink()
        await self.notify()
        return {'workspace_id': workspace_id, 'head': commit}

    def contribution(self, identity):
        with connect(self.database) as db:
            row = db.execute('SELECT * FROM contributions WHERE id=?', (identity,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Contribution not found')
        return dict(row)

    async def submitted_snapshot(self, workspace, expected):
        state = await self.snapshot(workspace['id'])
        if state['head'] != expected or workspace['head'] != expected:
            raise HTTPException(409, 'Source commit changed; reject and resubmit after inspecting the new changes')
        if state['changes']:
            raise HTTPException(409, 'Workspace has unfinished changes; commit them before submission or review')
        with connect(self.database) as db:
            task = db.execute('SELECT status FROM tasks WHERE id=?', (workspace['task_id'],)).fetchone()
        if task['status'] in ('queued', 'running'):
            raise HTTPException(409, 'Wait for task execution to stop before approving or merging')
        return state

    async def submit(self, workspace_id, expected, automatic=False):
        async with self.lock(workspace_id):
            workspace = self.workspace(workspace_id)
            state = await self.snapshot(workspace_id)
            if state['head'] != expected or workspace['head'] != expected or expected == workspace['base_head']:
                raise HTTPException(409, 'Submission must reference the current committed workspace changes')
            if state['changes']:
                raise HTTPException(409, 'Commit unfinished changes before submitting')
            repo = self.repository(workspace['repository_id'])
            target = await self.head(repo, repo['integration_branch'])
            identity, timestamp = str(uuid4()), utcnow()
            with connect(self.database) as db:
                if db.execute("SELECT 1 FROM contributions WHERE workspace_id=? AND status IN ('pending','approved','merging','merged','stale','conflict')", (workspace_id,)).fetchone():
                    raise HTTPException(409, 'This workspace already has a contribution; reject it before resubmitting')
                db.execute('INSERT INTO contributions VALUES (?,?,?,?,?,?,?,?,?,?)', (identity, workspace_id, expected, target, 'pending', '', None, None, timestamp, timestamp))
        await self.notify()
        return self.contribution(identity)

    async def contribution_diff(self, identity):
        item = self.contribution(identity)
        workspace = self.workspace(item['workspace_id'])
        repo = self.repository(workspace['repository_id'])
        base, proposed = await self.tree(repo, workspace['base_head']), await self.tree(repo, item['source_head'])
        changes = []
        for path in sorted(set(base) | set(proposed)):
            before, after = base.get(path, {}).get('data'), proposed.get(path, {}).get('data')
            if before != after:
                changes.append({'path': path, 'status': 'added' if before is None else 'deleted' if after is None else 'modified', 'diff': self.diff_text(before, after, path)})
        return {**item, 'changes': changes, 'current_source_head': await self.head(repo, workspace['branch']), 'current_target_head': await self.head(repo, repo['integration_branch']), 'integration_branch': repo['integration_branch']}

    async def review(self, identity, value: ReviewInput, approve):
        item = self.contribution(identity)
        async with self.lock(item['workspace_id']):
            item = self.contribution(identity)
            if item['status'] not in ('pending', 'approved', 'stale', 'conflict'):
                raise HTTPException(409, f'Cannot review a {item["status"]} contribution')
            if item['source_head'] != value.source_head:
                raise HTTPException(409, 'The reviewed source snapshot does not match this contribution')
            workspace = self.workspace(item['workspace_id'])
            repo = self.repository(workspace['repository_id'])
            if approve:
                await self.submitted_snapshot(workspace, value.source_head)
                if await self.head(repo, repo['integration_branch']) != value.target_head:
                    raise HTTPException(409, 'Integration branch changed; reload the diff before approving')
            with connect(self.database) as db:
                db.execute('UPDATE contributions SET status=?,target_head=?,review_note=?,error=NULL,updated_at=? WHERE id=?',
                           ('approved' if approve else 'rejected', value.target_head, value.note, utcnow(), identity))
        await self.notify()
        return self.contribution(identity)

    async def merge(self, identity):
        item = self.contribution(identity)
        workspace = self.workspace(item['workspace_id'])
        repo = self.repository(workspace['repository_id'])
        async with self.lock(repo['path']), self.lock(workspace['id']):
            item = self.contribution(identity)
            if item['status'] != 'approved':
                raise HTTPException(409, 'Explicit approval is required before merging')
            try:
                await self.submitted_snapshot(workspace, item['source_head'])
                if await self.head(repo, repo['integration_branch']) != item['target_head']:
                    raise HTTPException(409, 'Approved target changed; review and approve again')
                listed = await self.git.text(repo['path'], 'worktree', 'list', '--porcelain')
                if f'branch refs/heads/{repo["integration_branch"]}' in listed.splitlines():
                    raise HTTPException(409, 'Integration branch is checked out elsewhere; switch it away before merging')
                await self.tree(repo, item['source_head'])
                await self.tree(repo, item['target_head'])
                code, output = await self.git.run(repo['path'], 'merge-tree', '--write-tree', item['target_head'], item['source_head'], allowed=(0, 1))
                if code == 1:
                    detail = output.decode('utf-8', 'replace')[:6000]
                    with connect(self.database) as db:
                        db.execute("UPDATE contributions SET status='conflict',error=?,updated_at=? WHERE id=?", (detail, utcnow(), identity))
                    raise HTTPException(409, f'Merge conflict; no branch or user files changed. {detail}')
                tree = object_id(output.decode().splitlines()[0])
                commit = object_id(await self.git.text(repo['path'], 'commit-tree', tree, '-p', item['target_head'], '-p', item['source_head'], input=f'Approved Codeflux contribution {identity}\n'.encode(),
                                                      env={'GIT_AUTHOR_NAME': 'Codeflux approved integration', 'GIT_AUTHOR_EMAIL': 'integration@codeflux.invalid', 'GIT_COMMITTER_NAME': 'Codeflux approved integration', 'GIT_COMMITTER_EMAIL': 'integration@codeflux.invalid'}))
                with connect(self.database) as db:
                    db.execute("UPDATE contributions SET status='merging',merge_commit=?,updated_at=? WHERE id=?", (commit, utcnow(), identity))
                await self.git.text(repo['path'], 'update-ref', f'refs/heads/{repo["integration_branch"]}', commit, item['target_head'])
                with connect(self.database) as db:
                    db.execute("UPDATE contributions SET status='merged',error=NULL,updated_at=? WHERE id=?", (utcnow(), identity))
            except HTTPException as error:
                with connect(self.database) as db:
                    db.execute("UPDATE contributions SET status=CASE WHEN status='conflict' THEN status ELSE 'stale' END,error=?,updated_at=? WHERE id=?", (str(error.detail), utcnow(), identity))
                await self.notify()
                raise
        await self.notify()
        return self.contribution(identity)

    async def recover(self):
        with connect(self.database) as db:
            db.execute("UPDATE workspaces SET status='retained',error='Creation interrupted; artifacts retained for inspection',updated_at=? WHERE status='creating'", (utcnow(),))
            db.execute("UPDATE workspaces SET status='retained',error=COALESCE(error,'Task stopped; worktree retained for recovery'),updated_at=? WHERE task_id IN (SELECT id FROM tasks WHERE status IN ('failed','cancelled','interrupted'))", (utcnow(),))
            pending = [dict(row) for row in db.execute("SELECT * FROM contributions WHERE status='merging'")]
        for item in pending:
            try:
                workspace = self.workspace(item['workspace_id'])
                repo = self.repository(workspace['repository_id'])
                self.validate_repository_path(repo['path'])
                current = await self.head(repo, repo['integration_branch'])
                code, _ = await self.git.run(repo['path'], 'merge-base', '--is-ancestor', item['merge_commit'], current, allowed=(0, 1))
                status, error = ('merged', None) if code == 0 else ('stale', 'Interrupted integration; review and approve again')
            except Exception as failure:
                status, error = 'stale', str(failure)
            with connect(self.database) as db:
                db.execute('UPDATE contributions SET status=?,error=?,updated_at=? WHERE id=?', (status, error, utcnow(), item['id']))

    async def mark_task(self, workspace_id, status, error):
        with connect(self.database) as db:
            db.execute('UPDATE workspaces SET status=?,error=?,updated_at=? WHERE id=?', ('retained' if status != 'completed' else 'ready', error, utcnow(), workspace_id))
        await self.notify()


class WorkspaceSession:
    def __init__(self, manager, identity):
        self.manager, self.id = manager, identity

    async def write(self, path, content, delete=False):
        workspace = self.manager.workspace(self.id)
        repo = await self.manager.validate_workspace(workspace)
        baseline = await self.manager.tree(repo, workspace['base_head'])
        return await self.manager.edit(self.id, path, content, version(baseline.get(path, {}).get('data')), delete)

    async def commit(self, message):
        return await self.manager.commit(self.id, message)

    async def submit(self, expected):
        return await self.manager.submit(self.id, expected, automatic=True)
