from concurrent.futures import ThreadPoolExecutor
import json
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from backend.database import connect, engine_lease, initialize
from backend.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / 'engine.db')) as client:
        yield client


def task(client, **changes):
    response = client.post('/api/tasks', json={'title': 'Simulated work', 'capability': 'frontend', 'duration_seconds': 0.2, **changes})
    assert response.status_code == 201, response.text
    return response.json()


def wait_task(client, task_id, statuses, timeout=4):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = client.get(f'/api/tasks/{task_id}').json()
        if result['status'] in statuses:
            return result
        time.sleep(0.01)
    pytest.fail(f'Task did not reach {statuses}: {result}')


def test_agents_registration_configuration_and_unavailable_provider(client):
    agents = client.get('/api/agents').json()
    assert {a['name']: a['capabilities'] for a in agents} == {'Nova': ['frontend'], 'Atlas': ['backend'], 'Iris': ['database'], 'Pulse': ['testing']}
    value = {'name': 'Custom', 'capabilities': ['frontend', 'testing', 'testing']}
    one, two = client.post('/api/agents', json=value).json(), client.post('/api/agents', json=value).json()
    assert one['id'] != two['id'] and one['capabilities'] == ['frontend', 'testing']
    response = client.patch(f'/api/agents/{one["id"]}', json={'name': 'Changed', 'enabled': False})
    assert response.status_code == 200 and response.json()['status'] == 'disabled'
    response = client.patch(f'/api/agents/{one["id"]}', json={'enabled': True, 'provider': 'codex'})
    assert response.json()['status'] == 'blocked' and not response.json()['simulated']
    providers = client.get('/api/providers').json()
    assert [p['id'] for p in providers if p['available']] == ['simulated']


@pytest.mark.parametrize('value', [{'name': '', 'capabilities': ['frontend']}, {'name': 'x', 'capabilities': []}, {'name': 'x', 'capabilities': ['../files']}, {'name': 'x', 'capabilities': ['frontend'], 'provider': 'shell'}, {'name': 'x', 'capabilities': ['frontend'], 'enabled': 'yes'}])
def test_agent_validation(client, value):
    assert client.post('/api/agents', json=value).status_code == 422


@pytest.mark.parametrize('value', [{}, {'enabled': None}, {'name': None}, {'status': 'working'}, {'capabilities': []}])
def test_agent_patch_validation(client, value):
    assert client.patch('/api/agents/nova', json=value).status_code == 422


@pytest.mark.parametrize('value', [{'title': ''}, {'capability': '../shell'}, {'duration_seconds': 0}, {'duration_seconds': 61}, {'max_attempts': 0}, {'max_attempts': 6}, {'max_attempts': True}, {'failure_mode': 'random'}, {'unknown': 1}])
def test_task_validation(client, value):
    assert client.post('/api/tasks', json={'title': 'x', 'capability': 'frontend', **value}).status_code == 422


def test_capability_assignment_wait_enable_and_busy_configuration(client):
    assert client.patch('/api/agents/nova', json={'enabled': False}).status_code == 200
    assert client.post('/api/tasks', json={'title': 'Wrong agent', 'capability': 'frontend', 'agent_id': 'atlas'}).status_code == 422
    item = task(client, duration_seconds=3)
    time.sleep(0.04)
    queued = client.get(f'/api/tasks/{item["id"]}').json()
    assert queued['status'] == 'queued' and queued['attempts'] == 0
    assert client.patch(f'/api/tasks/{item["id"]}/assignment', json={'agent_id': 'atlas'}).status_code == 422
    assert client.patch(f'/api/tasks/{item["id"]}/assignment', json={'agent_id': 'nova'}).status_code == 200
    assert client.post(f'/api/tasks/{item["id"]}/start').status_code == 200
    assert client.patch('/api/agents/nova', json={'enabled': True}).status_code == 200
    running = wait_task(client, item['id'], ['running'])
    assert running['agent_id'] == 'nova' and running['attempts'] == 1
    assert client.patch('/api/agents/nova', json={'enabled': False}).status_code == 409
    assert client.post(f'/api/tasks/{item["id"]}/start').status_code == 409
    assert client.patch(f'/api/tasks/{item["id"]}/assignment', json={'agent_id': None}).status_code == 409
    assert client.post(f'/api/tasks/{item["id"]}/cancel').json()['status'] == 'cancelled'


def test_unavailable_provider_stays_blocked_until_reconfigured(client):
    client.patch('/api/agents/nova', json={'provider': 'claude'})
    item = task(client, agent_id='nova')
    time.sleep(0.04)
    assert client.get(f'/api/tasks/{item["id"]}').json()['attempts'] == 0
    client.patch('/api/agents/nova', json={'provider': 'simulated'})
    assert wait_task(client, item['id'], ['completed'])['agent_id'] == 'nova'


def test_failure_retry_limits_and_attempt_history(client):
    item = task(client, failure_mode='once')
    failed = wait_task(client, item['id'], ['failed'])
    assert 'Controlled simulated provider failure' in failed['error']
    assert next(a for a in client.get('/api/agents').json() if a['id'] == 'nova')['status'] == 'failed'
    time.sleep(0.05)
    assert client.get(f'/api/tasks/{item["id"]}').json()['attempts'] == 1
    assert client.post(f'/api/tasks/{item["id"]}/retry').status_code == 200
    result = wait_task(client, item['id'], ['completed'])
    assert result['result']['simulated'] and result['result']['attempt'] == 2
    assert result['result']['files_changed'] == []
    assert [h['status'] for h in result['history']] == ['failed', 'completed']
    assert result['progress'] == 100 and result['error'] is None
    assert client.post(f'/api/tasks/{item["id"]}/retry').status_code == 409
    limited = task(client, failure_mode='always', max_attempts=2)
    wait_task(client, limited['id'], ['failed'])
    client.post(f'/api/tasks/{limited["id"]}/retry')
    assert wait_task(client, limited['id'], ['failed'])['attempts'] == 2
    assert client.post(f'/api/tasks/{limited["id"]}/retry').status_code == 409


def test_running_and_queued_cancellation(client):
    item = task(client, duration_seconds=2)
    wait_task(client, item['id'], ['running'])
    queued = task(client)
    assert client.post(f'/api/tasks/{queued["id"]}/cancel').json()['attempts'] == 0
    assert client.post(f'/api/tasks/{item["id"]}/cancel').status_code == 200
    time.sleep(0.08)
    result = client.get(f'/api/tasks/{item["id"]}').json()
    assert result['status'] == 'cancelled' and result['result'] is None
    assert result['history'][0]['status'] == 'cancelled'
    assert next(a for a in client.get('/api/agents').json() if a['id'] == 'nova')['status'] == 'idle'
    assert client.post(f'/api/tasks/{item["id"]}/cancel').status_code == 409
    client.post(f'/api/tasks/{queued["id"]}/retry')
    assert wait_task(client, queued['id'], ['completed'])['attempts'] == 1


def test_concurrency_limit_and_duplicate_start_prevention(client):
    for i in range(5):
        client.post('/api/agents', json={'name': f'Extra {i}', 'capabilities': ['frontend']})
    items = [task(client, duration_seconds=0.8) for _ in range(7)]
    snapshot = client.get('/api/tasks').json()
    running = [t for t in snapshot if t['status'] == 'running']
    assert len(running) == 4
    assert len({t['agent_id'] for t in running}) == 4
    with ThreadPoolExecutor(max_workers=5) as pool:
        responses = list(pool.map(lambda _: client.post(f'/api/tasks/{running[0]["id"]}/start'), range(5)))
    assert all(r.status_code == 409 for r in responses)
    results = [wait_task(client, t['id'], ['completed']) for t in items]
    assert all(t['attempts'] == 1 and len(t['history']) == 1 for t in results)


def test_demo_is_atomic_concurrent_and_returns_results(client):
    started = time.monotonic()
    response = client.post('/api/demo')
    assert response.status_code == 201 and len(response.json()) == 4
    items = response.json()
    for item in items:
        wait_task(client, item['id'], ['running'])
    assert client.post('/api/demo').status_code == 409
    results = [wait_task(client, t['id'], ['completed'], timeout=8) for t in items]
    assert len({t['agent_id'] for t in results}) == 4
    assert {t['capability'] for t in results} == {'frontend', 'backend', 'database', 'testing'}
    assert max(t['started_at'] for t in results) < min(t['finished_at'] for t in results)
    assert time.monotonic() - started < 11  # A serial demo requires 24 seconds.
    assert all(t['result']['simulated'] for t in results)


def test_demo_preflight_does_not_create_partial_work(client):
    client.patch('/api/agents/iris', json={'enabled': False})
    assert client.post('/api/demo').status_code == 409
    assert client.get('/api/tasks').json() == []


def test_websocket_progress_is_live_and_explicitly_simulated(client):
    with client.websocket_connect('/ws/activity') as socket:
        socket.receive_json()
        item = task(client, duration_seconds=0.6)
        progresses = []
        while len(progresses) < 5:
            event = socket.receive_json()
            if event['type'] == 'task.progress':
                assert event['simulated'] and event['task_id'] == item['id']
                progresses.append(event['progress'])
        assert progresses == [20, 40, 60, 80, 100]
    assert wait_task(client, item['id'], ['completed'])['progress'] == 100


def test_restart_preserves_history_and_marks_interrupted(tmp_path):
    path = tmp_path / 'restart.db'
    with TestClient(create_app(path)) as first:
        complete = task(first)
        wait_task(first, complete['id'], ['completed'])
        running = task(first, duration_seconds=60)
        wait_task(first, running['id'], ['running'])
    # Simulate the on-disk states left by abrupt process termination.
    with connect(path) as db:
        db.execute("UPDATE tasks SET status='running' WHERE id=?", (running['id'],))
        db.execute("UPDATE task_attempts SET status='running' WHERE task_id=?", (running['id'],))
        db.execute("UPDATE agents SET status='working' WHERE id='nova'")
    with TestClient(create_app(path)) as second:
        result = second.get(f'/api/tasks/{running["id"]}').json()
        assert result['status'] == 'interrupted' and result['attempts'] == 1
        assert result['history'][0]['status'] == 'interrupted'
        assert 'retry manually' in result['error']
        assert second.get(f'/api/tasks/{complete["id"]}').json()['result']['simulated']
        assert next(a for a in second.get('/api/agents').json() if a['id'] == 'nova')['status'] == 'idle'


def test_project_delete_retains_task_history(client):
    project = client.post('/api/projects', json={'name': 'Keep task history'}).json()
    item = task(client, project_id=project['id'])
    wait_task(client, item['id'], ['completed'])
    assert client.delete(f'/api/projects/{project["id"]}').status_code == 204
    result = client.get(f'/api/tasks/{item["id"]}').json()
    assert result['project_id'] is None and len(result['history']) == 1


def test_phase1_migration_preserves_existing_data_and_is_repeatable(tmp_path):
    path = tmp_path / 'legacy.db'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL, prompt TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)')
        db.execute("INSERT INTO projects VALUES ('legacy','Original','','Keep prompt','draft','2026-01-01','2026-01-01')")
        db.execute('CREATE TABLE activity (id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL, project_id TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL)')
        db.execute("INSERT INTO activity (type,project_id,message,created_at) VALUES ('project.created','legacy','Original event','2026-01-01')")
    for _ in range(2):
        with TestClient(create_app(path)) as client:
            assert client.get('/api/projects/legacy').json()['prompt'] == 'Keep prompt'
            assert client.get('/api/activity').json()[0]['message'] == 'Original event'
            assert len(client.get('/api/agents').json()) == 4
    with connect(path) as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 3


def test_database_lease_prevents_second_engine(tmp_path):
    path = tmp_path / 'locked.db'
    with engine_lease(path):
        with pytest.raises(RuntimeError, match='already owns'):
            with engine_lease(path):
                pass
    with engine_lease(path):
        pass


def test_concurrent_retry_claims_only_one_new_attempt(client):
    item = task(client, failure_mode='once', duration_seconds=0.6)
    wait_task(client, item['id'], ['failed'])
    with ThreadPoolExecutor(max_workers=5) as pool:
        responses = list(pool.map(lambda _: client.post(f'/api/tasks/{item["id"]}/retry'), range(5)))
    assert sum(r.status_code == 200 for r in responses) == 1
    assert sum(r.status_code == 409 for r in responses) == 4
    result = wait_task(client, item['id'], ['completed'])
    assert result['attempts'] == 2 and len(result['history']) == 2


def test_queued_tasks_resume_and_agent_configuration_persists(tmp_path):
    path = tmp_path / 'queued.db'
    with TestClient(create_app(path)) as first:
        first.patch('/api/agents/nova', json={'enabled': False, 'name': 'Persistent Nova'})
        item = task(first)
        assert first.get(f'/api/tasks/{item["id"]}').json()['attempts'] == 0
    with TestClient(create_app(path)) as second:
        agent = next(a for a in second.get('/api/agents').json() if a['id'] == 'nova')
        assert agent['name'] == 'Persistent Nova' and agent['status'] == 'disabled'
        second.patch('/api/agents/nova', json={'enabled': True})
        assert wait_task(second, item['id'], ['completed'])['attempts'] == 1


def test_database_constraint_prevents_double_agent_claim(client):
    one = task(client, duration_seconds=5)
    wait_task(client, one['id'], ['running'])
    two = task(client)
    with pytest.raises(sqlite3.IntegrityError, match='UNIQUE'):
        with connect(client.app.state.engine.database) as db:
            db.execute("UPDATE tasks SET agent_id='nova', status='running' WHERE id=?", (two['id'],))


def test_cancellation_finishes_before_retry_is_accepted(client):
    item = task(client, duration_seconds=0.6)
    wait_task(client, item['id'], ['running'])
    assert client.post(f'/api/tasks/{item["id"]}/cancel').status_code == 200
    assert item['id'] not in client.app.state.engine.jobs
    assert next(a for a in client.get('/api/agents').json() if a['id'] == 'nova')['status'] == 'idle'
    assert client.post(f'/api/tasks/{item["id"]}/retry').status_code == 200
    result = wait_task(client, item['id'], ['completed'])
    assert result['attempts'] == 2
    assert [h['status'] for h in result['history']] == ['cancelled', 'completed']


def test_demo_requires_distinct_capable_agents(client):
    for agent_id in ('atlas', 'iris', 'pulse'):
        client.patch(f'/api/agents/{agent_id}', json={'enabled': False})
    client.patch('/api/agents/nova', json={'capabilities': ['frontend', 'backend', 'database', 'testing']})
    assert client.post('/api/demo').status_code == 409
    assert client.get('/api/tasks').json() == []


def test_demo_finds_distinct_assignment_for_overlapping_capabilities(client):
    client.patch('/api/agents/nova', json={'capabilities': ['frontend', 'database']})
    client.patch('/api/agents/iris', json={'capabilities': ['frontend']})
    response = client.post('/api/demo')
    assert response.status_code == 201
    tasks = response.json()
    assert len({t['requested_agent_id'] for t in tasks}) == 4
    assert next(t for t in tasks if t['capability'] == 'frontend')['requested_agent_id'] == 'iris'


def test_missing_entities_and_local_mutation_guards(client):
    assert client.get('/api/tasks/missing').status_code == 404
    assert client.post('/api/tasks/missing/cancel').status_code == 404
    assert client.patch('/api/agents/missing', json={'enabled': False}).status_code == 404
    assert client.post('/api/tasks', json={'title': 'x', 'capability': 'frontend', 'project_id': 'missing'}).status_code == 404
    assert client.post('/api/tasks', json={'title': 'x', 'capability': 'frontend', 'agent_id': 'missing'}).status_code == 404
    assert client.post('/api/demo', headers={'origin': 'https://evil.example'}).status_code == 403
