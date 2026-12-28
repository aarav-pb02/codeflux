import asyncio
import os
from pathlib import Path
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from backend.database import connect
from backend.main import create_app
from backend.git_runner import GitRunner
from backend.safe_files import SafeFiles, version


def git(path, *args, input=None):
    env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
    env.update({'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_AUTHOR_NAME': 'Test user', 'GIT_AUTHOR_EMAIL': 'test@example.invalid', 'GIT_COMMITTER_NAME': 'Test user', 'GIT_COMMITTER_EMAIL': 'test@example.invalid'})
    result = subprocess.run(['git', *args], cwd=path, env=env, input=input, capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr.decode('utf-8', 'replace')
    return result.stdout.decode('utf-8', 'replace').strip()


def repository(path):
    path.mkdir()
    git(path, 'init', '-b', 'main')
    (path / 'shared.txt').write_text('Original\n')
    git(path, 'add', 'shared.txt')
    git(path, 'commit', '-m', 'Initial')
    return path


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / 'app.db', authorized_roots=[tmp_path])) as client:
        yield client


def bind(client, path):
    project = client.post('/api/projects', json={'name': 'Authorized local project'}).json()
    response = client.post(f'/api/projects/{project["id"]}/repository', json={'path': str(path), 'authorize': True})
    assert response.status_code == 201, response.text
    return project, response.json()


def task(client, project_id, changes=(), **extra):
    response = client.post('/api/tasks', json={'project_id': project_id, 'title': 'Actual isolated file work', 'capability': 'frontend', 'duration_seconds': 0.3, 'file_changes': list(changes), **extra})
    assert response.status_code == 201, response.text
    return response.json()


def wait(client, task_id, status='completed', timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = client.get(f'/api/tasks/{task_id}').json()
        if result['status'] == status:
            return result
        if result['status'] == 'failed' and status != 'failed':
            pytest.fail(result['error'])
        time.sleep(0.02)
    pytest.fail(f'Timed out: {result}')


def workspace(client, task_id):
    return next(w for w in client.get('/api/workspaces').json() if w['task_id'] == task_id)


def submit(client, item):
    response = client.post(f'/api/workspaces/{item["id"]}/commit', json={'message': 'Commit assigned work'})
    assert response.status_code == 200, response.text
    response = client.post(f'/api/workspaces/{item["id"]}/submit', json={'head': response.json()['head']})
    assert response.status_code == 201, response.text
    return response.json()


def approve(client, contribution):
    snapshot = client.get(f'/api/contributions/{contribution["id"]}').json()
    response = client.post(f'/api/contributions/{contribution["id"]}/approve', json={'source_head': snapshot['source_head'], 'target_head': snapshot['current_target_head'], 'note': 'Explicit test approval'})
    assert response.status_code == 200, response.text
    return response.json()


def test_real_worktrees_preserve_user_changes_and_attribute_files(client, tmp_path):
    source = repository(tmp_path / 'repo')
    (source / 'shared.txt').write_text('User staged edit\n')
    git(source, 'add', 'shared.txt')
    (source / 'shared.txt').write_text('User unstaged edit\n')
    (source / 'untracked.txt').write_text('Keep me')
    status, index, head = git(source, 'status', '--porcelain'), (source / '.git/index').read_bytes(), git(source, 'rev-parse', 'HEAD')
    project, repo = bind(client, source)
    one = task(client, project['id'], [{'path': 'frontend/result.txt', 'content': 'Frontend data\n'}], duration_seconds=1)
    two = task(client, project['id'], [{'path': 'backend/result.txt', 'content': 'Backend data\n'}], capability='backend', duration_seconds=1)
    a, b = wait(client, one['id']), wait(client, two['id'])
    wa, wb = workspace(client, one['id']), workspace(client, two['id'])
    assert wa['path'] != wb['path'] and wa['branch'] != wb['branch']
    assert max(a['started_at'], b['started_at']) < min(a['finished_at'], b['finished_at'])
    assert Path(wa['path'], 'frontend/result.txt').read_text() == 'Frontend data\n'
    assert not Path(wb['path'], 'frontend/result.txt').exists()
    assert git(source, 'rev-parse', 'HEAD') == head
    assert git(source, 'status', '--porcelain') == status and (source / '.git/index').read_bytes() == index
    assert (source / 'shared.txt').read_text() == 'User unstaged edit\n'
    state = client.get(f'/api/workspaces/{wa["id"]}').json()
    assert state['changes'][0]['status'] == 'added'
    assert 'Frontend data' in client.get(f'/api/workspaces/{wa["id"]}/diff', params={'path': 'frontend/result.txt'}).json()['diff']
    contribution = submit(client, wa)
    assert 'Nova (simulated)' in git(source, 'show', '-s', '--format=%an', contribution['source_head'])
    assert client.post(f'/api/contributions/{contribution["id"]}/merge').status_code == 409
    approve(client, contribution)
    assert client.post(f'/api/contributions/{contribution["id"]}/merge').status_code == 200
    assert git(source, 'status', '--porcelain') == status and (source / '.git/index').read_bytes() == index
    assert git(source, 'rev-parse', 'HEAD') == head
    assert 'frontend/result.txt' in git(source, 'ls-tree', '-r', '--name-only', repo['integration_branch'])


def test_workspace_demo_actual_commits_messages_and_approved_integration(client):
    response = client.post('/api/workspace-demo')
    assert response.status_code == 201, response.text
    demo = response.json()
    for item in demo['tasks']:
        wait(client, item['id'])
    contributions = [c for c in client.get('/api/contributions').json() if c['project_id'] == demo['project_id']]
    assert len(contributions) == 2 and all(c['status'] == 'pending' for c in contributions)
    assert client.post(f'/api/repositories/{demo["repository"]["id"]}/verify-demo').status_code == 409
    for contribution in contributions:
        detail = client.get(f'/api/contributions/{contribution["id"]}').json()
        assert detail['changes'] and any(change['diff'] for change in detail['changes'])
        approve(client, contribution)
        merged = client.post(f'/api/contributions/{contribution["id"]}/merge')
        assert merged.status_code == 200, merged.text
    verified = client.post(f'/api/repositories/{demo["repository"]["id"]}/verify-demo')
    assert verified.status_code == 200 and verified.json()['passed']
    messages = client.get('/api/messages', params={'project_id': demo['project_id']}).json()
    assert {'question', 'reply'} <= {message['type'] for message in messages}
    files = client.get(f'/api/repositories/{demo["repository"]["id"]}/integrated-files').json()['files']
    assert {'backend/calculator.py', 'frontend/index.html'} <= {entry['path'] for entry in files}


def test_conflict_detection_never_changes_original_tree(client, tmp_path):
    source = repository(tmp_path / 'repo')
    project, repo = bind(client, source)
    first = task(client, project['id'], [{'path': 'shared.txt', 'content': 'First change\n'}], auto_submit=True)
    second = task(client, project['id'], [{'path': 'shared.txt', 'content': 'Conflicting change\n'}], capability='backend', auto_submit=True)
    wait(client, first['id']); wait(client, second['id'])
    contributions = client.get('/api/contributions').json()
    approve(client, contributions[0])
    assert client.post(f'/api/contributions/{contributions[0]["id"]}/merge').status_code == 200
    target = git(source, 'rev-parse', f'refs/heads/{repo["integration_branch"]}')
    approve(client, contributions[1])
    response = client.post(f'/api/contributions/{contributions[1]["id"]}/merge')
    assert response.status_code == 409 and 'conflict' in response.json()['detail'].lower()
    assert git(source, 'rev-parse', f'refs/heads/{repo["integration_branch"]}') == target
    assert (source / 'shared.txt').read_text() == 'Original\n'
    assert not (source / '.git/MERGE_HEAD').exists()
    assert next(c for c in client.get('/api/contributions').json() if c['id'] == contributions[1]['id'])['status'] == 'conflict'


def test_expected_versions_added_modified_deleted_and_rejection(client, tmp_path):
    project, _ = bind(client, repository(tmp_path / 'repo'))
    item = task(client, project['id'])
    wait(client, item['id'])
    ws = workspace(client, item['id'])
    path = f'/api/workspaces/{ws["id"]}/file'
    read = client.get(path, params={'path': 'shared.txt'}).json()
    assert client.put(path, params={'path': 'shared.txt'}, json={'content': 'Wrong', 'expected_version': 'missing'}).status_code == 409
    saved = client.put(path, params={'path': 'shared.txt'}, json={'content': 'Edited', 'expected_version': read['version']})
    assert saved.status_code == 200
    assert client.put(path, params={'path': 'shared.txt'}, json={'content': 'Stale', 'expected_version': read['version']}).status_code == 409
    assert client.delete(path, params={'path': 'shared.txt', 'expected_version': saved.json()['version']}).status_code == 200
    assert client.get(f'/api/workspaces/{ws["id"]}').json()['changes'][0]['status'] == 'deleted'
    contribution = submit(client, ws)
    detail = client.get(f'/api/contributions/{contribution["id"]}').json()
    review = {'source_head': detail['source_head'], 'target_head': detail['current_target_head'], 'note': 'Do not integrate this deletion'}
    assert client.post(f'/api/contributions/{contribution["id"]}/reject', json=review).json()['status'] == 'rejected'
    assert client.post(f'/api/contributions/{contribution["id"]}/merge').status_code == 409
    assert Path(ws['path']).exists()


@pytest.mark.parametrize('path', ['../shared.txt', '/outside', 'C:/outside', 'C:outside', 'dir\\outside', '.git/config', '.GiT/HEAD', 'file:stream', 'NUL', 'dir/../outside'])
def test_path_traversal_and_git_internals_are_blocked(client, tmp_path, path):
    project, _ = bind(client, repository(tmp_path / 'repo'))
    item = task(client, project['id']); wait(client, item['id'])
    ws = workspace(client, item['id'])
    response = client.get(f'/api/workspaces/{ws["id"]}/file', params={'path': path})
    assert response.status_code in (403, 422), response.text


def test_unauthorized_repository_and_unsafe_config(client, tmp_path):
    source = repository(tmp_path / 'repo')
    project = client.post('/api/projects', json={'name': 'Scope'}).json()
    route = f'/api/projects/{project["id"]}/repository'
    assert client.post(route, json={'path': str(source), 'authorize': False}).status_code == 403
    assert client.post(route, json={'path': str(tmp_path.parent), 'authorize': True}).status_code == 403
    git(source, 'config', 'filter.evil.smudge', 'do-not-execute')
    assert client.post(route, json={'path': str(source), 'authorize': True}).status_code == 403


def test_hardlinks_are_not_followed(client, tmp_path):
    project, _ = bind(client, repository(tmp_path / 'repo'))
    item = task(client, project['id']); wait(client, item['id'])
    ws = workspace(client, item['id'])
    outside = tmp_path / 'outside.txt'; outside.write_text('Never change me')
    os.link(outside, Path(ws['path']) / 'linked.txt')
    route = f'/api/workspaces/{ws["id"]}/file'
    assert client.get(route, params={'path': 'linked.txt'}).status_code == 403
    assert client.put(route, params={'path': 'linked.txt'}, json={'content': 'Wrong', 'expected_version': version(b'Never change me')}).status_code == 403
    assert outside.read_text() == 'Never change me'


def test_failed_and_cancelled_tasks_retain_workspaces(client, tmp_path):
    project, _ = bind(client, repository(tmp_path / 'repo'))
    failed = task(client, project['id'], [{'path': 'unfinished.txt', 'content': 'Recover me'}], failure_mode='always')
    wait(client, failed['id'], 'failed')
    ws = workspace(client, failed['id'])
    assert ws['status'] == 'retained' and Path(ws['path'], 'unfinished.txt').read_text() == 'Recover me'
    cancelled = task(client, project['id'], [{'path': 'cancelled.txt', 'content': 'Keep cancelled edits'}], duration_seconds=5)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        items = client.get('/api/workspaces').json()
        found = next((w for w in items if w['task_id'] == cancelled['id']), None)
        if found and Path(found['path'], 'cancelled.txt').exists():
            break
        time.sleep(0.02)
    assert client.post(f'/api/tasks/{cancelled["id"]}/cancel').status_code == 200
    assert Path(found['path'], 'cancelled.txt').read_text() == 'Keep cancelled edits'


def test_approved_snapshot_is_revalidated_before_merge(client, tmp_path):
    project, repo = bind(client, repository(tmp_path / 'repo'))
    item = task(client, project['id'], [{'path': 'change.txt', 'content': 'Review this'}], auto_submit=True)
    result = wait(client, item['id'])
    contribution = next(c for c in client.get('/api/contributions').json() if c['id'] == result['result']['contribution_id'])
    approve(client, contribution)
    ws = workspace(client, item['id'])
    Path(ws['path'], 'change.txt').write_text('Unreviewed external edit')
    response = client.post(f'/api/contributions/{contribution["id"]}/merge')
    assert response.status_code == 409
    assert git(repo['path'], 'rev-parse', repo['integration_branch']) == repo['initial_head']


def test_target_advancing_requires_new_explicit_approval(client, tmp_path):
    project, repo = bind(client, repository(tmp_path / 'repo'))
    ids = []
    for name, capability in [('frontend.txt', 'frontend'), ('backend.txt', 'backend')]:
        item = task(client, project['id'], [{'path': name, 'content': name}], capability=capability, auto_submit=True)
        ids.append(item['id'])
    for identity in ids:
        wait(client, identity)
    contributions = client.get('/api/contributions').json()
    for item in contributions:
        approve(client, item)
    first, second = contributions
    assert client.post(f'/api/contributions/{first["id"]}/merge').status_code == 200
    target = git(repo['path'], 'rev-parse', repo['integration_branch'])
    response = client.post(f'/api/contributions/{second["id"]}/merge')
    assert response.status_code == 409 and 'target' in response.text.lower()
    assert git(repo['path'], 'rev-parse', repo['integration_branch']) == target
    approve(client, second)
    assert client.post(f'/api/contributions/{second["id"]}/merge').status_code == 200


def test_source_movement_and_checked_out_integration_are_blocked(client, tmp_path):
    source = repository(tmp_path / 'repo')
    project, repo = bind(client, source)
    item = task(client, project['id'], [{'path': 'new.txt', 'content': 'Changed'}], auto_submit=True)
    wait(client, item['id'])
    contribution = client.get('/api/contributions').json()[0]
    approve(client, contribution)
    git(source, 'switch', repo['integration_branch'])
    response = client.post(f'/api/contributions/{contribution["id"]}/merge')
    assert response.status_code == 409 and 'checked out' in response.text
    git(source, 'switch', 'main')
    approve(client, contribution)
    ws = workspace(client, item['id'])
    git(source, 'update-ref', f'refs/heads/{ws["branch"]}', repo['initial_head'])
    assert client.post(f'/api/contributions/{contribution["id"]}/merge').status_code == 409
    assert git(source, 'rev-parse', repo['integration_branch']) == repo['initial_head']


def test_workspace_metadata_and_interrupted_merge_recover_after_restart(tmp_path):
    database = tmp_path / 'app.db'
    source = repository(tmp_path / 'repo')
    with TestClient(create_app(database, authorized_roots=[tmp_path])) as first:
        project, _ = bind(first, source)
        item = task(first, project['id'], [{'path': 'durable.txt', 'content': 'Persisted work'}], auto_submit=True)
        wait(first, item['id'])
        ws = workspace(first, item['id'])
        contribution = first.get('/api/contributions').json()[0]
        approve(first, contribution)
        assert first.post(f'/api/contributions/{contribution["id"]}/merge').status_code == 200
    with connect(database) as db:
        db.execute("UPDATE tasks SET status='running' WHERE id=?", (item['id'],))
        db.execute("UPDATE task_attempts SET status='running' WHERE task_id=?", (item['id'],))
        db.execute("UPDATE workspaces SET status='creating' WHERE id=?", (ws['id'],))
        db.execute("UPDATE contributions SET status='merging' WHERE id=?", (contribution['id'],))
    with TestClient(create_app(database, authorized_roots=[tmp_path])) as second:
        assert second.get(f'/api/tasks/{item["id"]}').json()['status'] == 'interrupted'
        recovered = workspace(second, item['id'])
        assert recovered['status'] == 'retained' and recovered['branch'] == ws['branch']
        assert second.get('/api/contributions').json()[0]['status'] == 'merged'
        assert second.get(f'/api/workspaces/{ws["id"]}/file', params={'path': 'durable.txt'}).json()['content'] == 'Persisted work'
        assert second.delete(f'/api/projects/{project["id"]}').status_code == 409


def test_ignored_files_empty_file_updates_and_no_git_hooks(client, tmp_path):
    source = repository(tmp_path / 'repo')
    (source / '.gitignore').write_text('ignored.txt\n')
    (source / 'empty.txt').write_bytes(b'')
    git(source, 'add', '.gitignore', 'empty.txt'); git(source, 'commit', '-m', 'Add ignore and empty file')
    sentinel = tmp_path / 'hook-executed'
    hook = source / '.git/hooks/pre-commit'
    hook.write_text(f'#!/bin/sh\necho unsafe > "{sentinel.as_posix()}"\n')
    hook.chmod(0o755)
    project, _ = bind(client, source)
    item = task(client, project['id'], [{'path': 'empty.txt', 'content': 'Previously empty'}])
    wait(client, item['id']); ws = workspace(client, item['id'])
    Path(ws['path'], 'ignored.txt').write_text('Excluded')
    state = client.get(f'/api/workspaces/{ws["id"]}').json()
    assert [change['path'] for change in state['changes']] == ['empty.txt']
    contribution = submit(client, ws)
    assert contribution['status'] == 'pending' and not sentinel.exists()
    assert not git(source, 'ls-tree', '-r', '--name-only', contribution['source_head']).endswith('ignored.txt')


def test_junction_or_symlink_escape_and_marker_tampering_are_blocked(client, tmp_path):
    project, _ = bind(client, repository(tmp_path / 'repo'))
    item = task(client, project['id']); wait(client, item['id']); ws = workspace(client, item['id'])
    outside = tmp_path / 'outside'; outside.mkdir(); (outside / 'secret.txt').write_text('Outside data')
    link = Path(ws['path']) / 'escape'
    if os.name == 'nt':
        result = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', 'New-Item -ItemType Junction -Path $env:CODEFLUX_TEST_LINK -Target $env:CODEFLUX_TEST_TARGET -ErrorAction Stop | Out-Null'], env={**os.environ, 'CODEFLUX_TEST_LINK': str(link), 'CODEFLUX_TEST_TARGET': str(outside)}, capture_output=True, timeout=20)
        assert result.returncode == 0, result.stderr.decode('utf-8', 'replace')
    else:
        link.symlink_to(outside, target_is_directory=True)
    assert client.get(f'/api/workspaces/{ws["id"]}/file', params={'path': 'escape/secret.txt'}).status_code == 403
    marker = Path(ws['path']) / '.git'
    with marker.open('r+b') as changed_marker:
        changed_marker.write(f'gitdir: {outside}\n'.encode())
        changed_marker.truncate()
    assert client.get(f'/api/workspaces/{ws["id"]}/file', params={'path': 'shared.txt'}).status_code == 403
    assert (outside / 'secret.txt').read_text() == 'Outside data'


def test_git_availability_and_inline_unsafe_configuration(client, tmp_path):
    source = repository(tmp_path / 'repo')
    with (source / '.git/config').open('a') as config:
        config.write('\n[core] worktree = C:/outside\n')
    project = client.post('/api/projects', json={'name': 'Unsafe config'}).json()
    assert client.post(f'/api/projects/{project["id"]}/repository', json={'path': str(source), 'authorize': True}).status_code == 403
    client.app.state.engine.workspaces.git.executable = None
    response = client.get('/api/workspace/config').json()
    assert not response['git']['available'] and 'Git' in response['git']['error']
    assert client.get('/api/health').json()['status'] == 'ok'


def test_git_reads_output_while_writing_large_batch_input(tmp_path):
    source = repository(tmp_path / 'repo')
    hooks = tmp_path / 'empty-hooks'; hooks.mkdir()
    payload = b'x' * 1024
    oid = git(source, 'hash-object', '-w', '--stdin', input=payload)
    runner = GitRunner(hooks)
    # Larger than subprocess pipe buffers in both directions: sequential IO deadlocks.
    code, output = asyncio.run(runner.run(source, 'cat-file', '--batch', input=((oid + '\n') * 3000).encode()))
    assert code == 0 and output.count(payload) == 3000


def test_disappearing_git_lock_does_not_fail_concurrent_metadata_scan(client,tmp_path,monkeypatch):
    source=repository(tmp_path/'repo')
    bind(client,source)
    lock=source/'.git'/'index.lock'
    lock.write_bytes(b'')
    original=Path.lstat
    disappeared=False
    def racing_lstat(path,*args,**kwargs):
        nonlocal disappeared
        if path==lock and not disappeared:
            disappeared=True
            lock.unlink()
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'lstat',racing_lstat)
    response=client.get('/api/repositories')
    assert response.status_code==200,response.text
    assert disappeared and response.json()[0]['error'] is None
