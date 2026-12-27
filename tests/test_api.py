from concurrent.futures import ThreadPoolExecutor
import sqlite3

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / 'test.db', tmp_path / 'dist')) as client:
        yield client


def test_health_empty_and_simulations(client):
    assert client.get('/api/health').json() == {'status': 'ok', 'database': 'ok', 'phase': 2, 'engine_error': None}
    assert client.get('/api/projects').json() == []
    assert client.get('/api/activity').json() == []
    agents = client.get('/api/agents').json()
    assert len(agents) == 4
    assert all(a['status'] == 'idle' and a['provider'] == 'simulated' and a['simulated'] for a in agents)


def test_crud_and_activity(client):
    response = client.post('/api/projects', json={'name': ' Mission ', 'prompt': 'Build a tool'})
    assert response.status_code == 201
    project = response.json()
    assert project['name'] == 'Mission'
    assert project['status'] == 'draft'
    path = f"/api/projects/{project['id']}"
    assert client.get(path).json() == project
    response = client.patch(path, json={'name': 'Updated', 'status': 'active', 'description': 'New context'})
    assert response.status_code == 200
    assert response.json()['prompt'] == 'Build a tool'
    assert response.json()['updated_at'] >= project['updated_at']
    assert client.get('/api/projects').json()[0]['name'] == 'Updated'
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get('/api/projects').json() == []
    assert [e['type'] for e in client.get('/api/activity').json()] == ['project.deleted', 'project.updated', 'project.created']


@pytest.mark.parametrize('payload', [{}, {'name': ''}, {'name': '   '}, {'name': 'x'*101}, {'name': 'ok', 'status': 'running'}, {'name': 'ok', 'prompt': 'x'*20001}, {'name': 'ok', 'description': 'x'*1001}, {'name': 'ok', 'path': '../secrets'}, {'name': 12}])
def test_invalid_create(client, payload):
    assert client.post('/api/projects', json=payload).status_code == 422
    assert client.get('/api/projects').json() == []


@pytest.mark.parametrize('payload', [{}, {'name': None}, {'description': None}, {'prompt': None}, {'status': None}, {'status': 'bad'}, {'name': ' '}, {'unknown': 1}])
def test_invalid_update(client, payload):
    project = client.post('/api/projects', json={'name': 'Original'}).json()
    path = f"/api/projects/{project['id']}"
    assert client.patch(path, json=payload).status_code == 422
    assert client.get(path).json()['name'] == 'Original'


def test_missing_project(client):
    for method, kwargs in [('get', {}), ('patch', {'json': {'name': 'x'}}), ('delete', {})]:
        assert getattr(client, method)('/api/projects/missing', **kwargs).status_code == 404


def test_restart_persistence(tmp_path):
    db = tmp_path / 'persistent.db'
    with TestClient(create_app(db)) as first:
        project = first.post('/api/projects', json={'name': 'Persist', 'prompt': 'Remember this'}).json()
    with TestClient(create_app(db)) as second:
        assert second.get(f"/api/projects/{project['id']}").json() == project
        assert second.get('/api/activity').json()[0]['project_id'] == project['id']


def test_websocket_broadcast_and_cleanup(client):
    with client.websocket_connect('/ws/activity') as one, client.websocket_connect('/ws/activity') as two:
        assert one.receive_json()['type'] == 'connected'
        assert two.receive_json()['type'] == 'connected'
        project = client.post('/api/projects', json={'name': 'Live'}).json()
        first, second = one.receive_json(), two.receive_json()
        assert first == second
        assert first['project_id'] == project['id']
        assert first['type'] == 'project.created'
        client.patch(f"/api/projects/{project['id']}", json={'status': 'active'})
        assert one.receive_json()['type'] == 'project.updated'
        assert two.receive_json()['type'] == 'project.updated'
        client.delete(f"/api/projects/{project['id']}")
        assert one.receive_json()['type'] == 'project.deleted'
        assert two.receive_json()['type'] == 'project.deleted'
    assert client.post('/api/projects', json={'name': 'After disconnect'}).status_code == 201


def test_local_browser_guards(client):
    assert client.post('/api/projects', json={'name': 'Blocked'}, headers={'origin': 'https://evil.example'}).status_code == 403
    assert client.get('/api/health', headers={'host': 'evil.example'}).status_code == 400
    assert client.post('/api/projects', json={'name': 'Allowed'}, headers={'origin': 'http://testserver'}).status_code == 201
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect('/ws/activity', headers={'origin': 'https://evil.example'}):
            pass


def test_frontend_and_api_fallback(tmp_path):
    dist = tmp_path / 'dist'
    (dist / 'assets').mkdir(parents=True)
    (dist / 'index.html').write_text('<html>Conflux</html>')
    (dist / 'assets' / 'app.js').write_text('console.log("ok")')
    with TestClient(create_app(tmp_path / 'test.db', dist)) as client:
        assert 'Conflux' in client.get('/').text
        assert 'Conflux' in client.get('/projects').text
        assert client.get('/assets/app.js').status_code == 200
        assert client.get('/api/missing').status_code == 404
        assert client.get('/ws/missing').status_code == 404
        assert client.get('/assets/missing.js').status_code == 404


def test_missing_build(client):
    assert client.get('/').status_code == 503
    assert 'setup.ps1' in client.get('/').json()['detail']


def test_sql_input_and_concurrent_creation(client):
    names = ["Robert'); DROP TABLE projects;--"] + [f'Project {i}' for i in range(9)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda name: client.post('/api/projects', json={'name': name}), names))
    assert all(response.status_code == 201 for response in responses)
    assert len(client.get('/api/projects').json()) == 10


def test_database_error_details_and_atomic_rollback(tmp_path):
    path = tmp_path / 'failure.db'
    with TestClient(create_app(path)) as client:
        with sqlite3.connect(path) as db:
            db.execute('DROP TABLE activity')
        response = client.post('/api/projects', json={'name': 'Must roll back'})
        assert response.status_code == 503
        assert response.json()['detail'] == 'SQLite: no such table: activity'
        assert client.get('/api/projects').json() == []
