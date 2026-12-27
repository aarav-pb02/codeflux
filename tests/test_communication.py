import asyncio
from functools import partial
import json
import time

import pytest
from fastapi.testclient import TestClient

from backend.communication import MessageInput
from backend.database import connect
from backend.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / 'communication.db')) as client:
        yield client


def project(client, agents=('nova', 'atlas', 'pulse'), prompt='Build a useful calculator'):
    result = client.post('/api/projects', json={'name': 'Communication test', 'prompt': prompt}).json()
    for agent_id in agents:
        assert client.post(f'/api/projects/{result["id"]}/agents', json={'agent_id': agent_id}).status_code == 200
    return result['id']


def call(client, function, *args, **kwargs):
    return client.portal.call(partial(function, *args, **kwargs))


def create_task(client, project_id, capability='frontend', **changes):
    response = client.post('/api/tasks', json={'project_id': project_id, 'title': 'Communication task', 'capability': capability, 'duration_seconds': 0.2, **changes})
    assert response.status_code == 201, response.text
    return response.json()


def wait_task(client, task_id, status, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = client.get(f'/api/tasks/{task_id}').json()
        if result['status'] == status:
            return result
        time.sleep(0.01)
    pytest.fail(f'Expected {status}, got {result}')


def test_direct_broadcast_async_inboxes_and_idempotency(client):
    pid = project(client)
    bus = client.app.state.engine.communication
    nova, atlas, pulse = [bus.channel(pid, agent) for agent in ('nova', 'atlas', 'pulse')]
    first = call(client, nova.send, 'atlas', 'Use versioned API', idempotency_key='same-command')
    assert call(client, nova.send, 'atlas', 'Use versioned API', idempotency_key='same-command')['id'] == first['id']
    received = call(client, atlas.receive, timeout=0.5)
    assert received['id'] == first['id'] and received['sender'] == 'nova'
    with pytest.raises(TimeoutError):
        call(client, atlas.receive, timeout=0.03)
    broadcast = call(client, nova.send, None, 'Shared decision', 'broadcast')
    assert call(client, atlas.receive, timeout=0.5)['id'] == broadcast['id']
    assert call(client, pulse.receive, timeout=0.5)['id'] == broadcast['id']
    filtered = client.get('/api/messages', params={'project_id': pid, 'agent_id': 'pulse', 'type': 'broadcast'}).json()
    assert [m['id'] for m in filtered] == [broadcast['id']]
    with connect(bus.database) as db:
        assert db.execute('SELECT COUNT(*) FROM messages WHERE id=?', (first['id'],)).fetchone()[0] == 1
        assert db.execute('SELECT consumed_at FROM message_deliveries WHERE message_id=? AND agent_id=?', (first['id'], 'atlas')).fetchone()[0]


def test_question_reply_and_request_correlation(client):
    pid = project(client)
    bus = client.app.state.engine.communication
    frontend, backend = bus.channel(pid, 'nova'), bus.channel(pid, 'atlas')

    async def exchange():
        async def answer():
            question = await backend.receive(1, ['question'])
            return await backend.reply(question, 'Contract: POST /api/math')
        worker = asyncio.create_task(answer())
        question, response = await frontend.request('atlas', 'Which endpoint?', 1)
        await worker
        return question, response

    question, response = call(client, exchange)
    assert question['correlation_id'] == question['id'] == response['correlation_id']
    assert response['recipient'] == 'nova' and response['content'] == 'Contract: POST /api/math'
    thread = client.get('/api/messages', params={'project_id': pid, 'correlation_id': question['id']}).json()
    assert len(thread) == 2 and {m['type'] for m in thread} == {'question', 'reply'}
    assert client.get('/api/communication/waiting').json() == []


def test_cross_project_and_spoofed_messages_are_rejected(client):
    one = project(client, ('nova',))
    two = project(client, ('atlas',))
    bus = client.app.state.engine.communication
    with pytest.raises(Exception) as error:
        call(client, bus.channel(one, 'nova').send, 'atlas', 'Do not cross projects')
    assert error.value.status_code == 403
    message = client.post(f'/api/projects/{one}/messages', json={'recipient': 'nova', 'content': 'Local only'}).json()
    response = client.post(f'/api/projects/{two}/messages', json={'recipient': 'atlas', 'content': 'Invalid thread', 'correlation_id': message['id']})
    assert response.status_code == 422
    assert client.post(f'/api/projects/{one}/messages', json={'sender': 'atlas', 'recipient': 'nova', 'content': 'Spoof'}).status_code == 422
    assert client.get('/api/messages', params={'project_id': one, 'agent_id': 'atlas'}).status_code == 403
    assert client.post(f'/api/projects/{one}/messages', json={'recipient': 'nova', 'type': 'reply', 'content': 'Not an answer', 'correlation_id': message['id']}).status_code == 422
    assert client.get('/api/messages', params={'project_id': two}).json() == []


@pytest.mark.parametrize('payload', [{'content': ''}, {'type': 'unknown'}, {'type': 'broadcast', 'recipient': 'nova'}, {'type': 'progress'}, {'content': 'x'*4001}, {'correlation_id': 'missing'}])
def test_message_validation(client, payload):
    pid = project(client)
    assert client.post(f'/api/projects/{pid}/messages', json={'recipient': 'nova', 'content': 'Hello', **payload}).status_code == 422


def test_idempotency_conflict_and_reply_authorization(client):
    pid = project(client)
    path = f'/api/projects/{pid}/messages'
    value = {'recipient': 'nova', 'content': 'Original', 'idempotency_key': 'stable'}
    assert client.post(path, json=value).status_code == 201
    assert client.post(path, json={**value, 'content': 'Changed'}).status_code == 409
    bus = client.app.state.engine.communication
    question = call(client, bus.channel(pid, 'nova').send, 'atlas', 'Contract?', 'question')
    with pytest.raises(Exception) as error:
        call(client, bus.channel(pid, 'pulse').reply, question, 'Unauthorized answer')
    assert error.value.status_code == 422


def test_received_user_instruction_changes_simulated_result(client):
    pid = project(client)
    item = create_task(client, pid, duration_seconds=0.8)
    message = client.post(f'/api/projects/{pid}/messages', json={'recipient': 'nova', 'content': 'Use compact numeric labels'}).json()
    result = wait_task(client, item['id'], 'completed')['result']
    assert 'Use compact numeric labels' in result['summary']
    assert message['id'] in [m['id'] for m in result['received_messages']]


def test_context_is_scoped_compact_and_not_conversation_history(client):
    pid = project(client, prompt='Long requirement ' * 1000)
    for key, capability in [('frontend-interface', 'frontend'), ('backend-secret-scope', 'backend')]:
        assert client.put(f'/api/projects/{pid}/context', json={'key': key, 'kind': 'contract', 'summary': key, 'value': {'path': '/api/numbers'}, 'capabilities': [capability]}).status_code == 200
    response = client.get(f'/api/projects/{pid}/context', params={'agent_id': 'nova'}).json()
    keys = [entry['key'] for entry in response['entries']]
    assert 'frontend-interface' in keys and 'backend-secret-scope' not in keys
    assert len(response['summary']) <= 2400 and 'value' not in response['entries'][0]
    item = create_task(client, pid)
    result = wait_task(client, item['id'], 'completed')['result']
    assert 'frontend-interface' in result['context_keys'] and 'backend-secret-scope' not in result['context_keys']
    assert client.put(f'/api/projects/{pid}/context', json={'key': 'task:spoof', 'kind': 'decision', 'summary': 'invalid', 'value': {}}).status_code == 422
    other = project(client, ('iris',))
    assert client.get(f'/api/projects/{other}/context', params={'agent_id': 'nova'}).status_code == 403


def test_dependencies_unblock_and_handoffs_are_delivered(client):
    pid = project(client)
    parent = create_task(client, pid, 'backend', duration_seconds=0.4)
    child = create_task(client, pid, depends_on=[parent['id']])
    result = wait_task(client, child['id'], 'completed')
    prerequisite = client.get(f'/api/tasks/{parent["id"]}').json()
    assert result['started_at'] >= prerequisite['finished_at']
    assert result['depends_on'] == [parent['id']]
    assert len(result['result']['handoff_message_ids']) == 1
    handoffs = client.get('/api/messages', params={'project_id': pid, 'type': 'handoff'}).json()
    assert handoffs[0]['id'] == result['result']['handoff_message_ids'][0]
    assert json.loads(handoffs[0]['content'])['task_id'] == parent['id']


def test_cycles_cross_project_dependencies_and_failure_propagation(client):
    pid = project(client)
    client.patch('/api/agents/nova', json={'enabled': False})
    parent = create_task(client, pid)
    child = create_task(client, pid, depends_on=[parent['id']])
    grandchild = create_task(client, pid, 'testing', depends_on=[child['id']])
    assert client.patch(f'/api/tasks/{parent["id"]}/dependencies', json={'depends_on': [child['id']]}).status_code == 409
    assert client.patch(f'/api/tasks/{parent["id"]}/dependencies', json={'depends_on': [parent['id']]}).status_code == 409
    other = project(client)
    assert client.post('/api/tasks', json={'title': 'Cross-project', 'project_id': other, 'capability': 'frontend', 'depends_on': [parent['id']]}).status_code == 422
    assert client.post(f'/api/tasks/{parent["id"]}/cancel').status_code == 200
    assert 'Dependency' in wait_task(client, child['id'], 'failed')['error']
    assert wait_task(client, grandchild['id'], 'failed')['attempts'] == 0
    assert client.post(f'/api/tasks/{child["id"]}/retry').status_code == 409


def test_calculator_demo_uses_bus_contract_and_dependencies(client):
    response = client.post('/api/collaboration-demo', json={'endpoint': '/api/custom-calc', 'operation': 'multiply', 'a': 8, 'b': 2})
    assert response.status_code == 201, response.text
    data = response.json()
    results = [wait_task(client, item['id'], 'completed') for item in data['tasks']]
    backend, frontend, testing = [item['result'] for item in results]
    assert backend['contract'] == frontend['used_contract']
    assert frontend['request']['url'] == '/api/custom-calc' and frontend['preview_result'] == 16
    assert testing['validation']['passed'] and testing['validation']['actual'] == 16
    assert len(testing['handoff_message_ids']) == 2
    assert results[2]['started_at'] >= max(results[0]['finished_at'], results[1]['finished_at'])
    messages = client.get('/api/messages', params={'project_id': data['project_id']}).json()
    question = next(m for m in messages if m['type'] == 'question')
    reply = next(m for m in messages if m['type'] == 'reply')
    assert question['id'] == reply['correlation_id'] == frontend['question_id']
    assert json.loads(reply['content']) == frontend['used_contract']
    assert {'question', 'reply', 'progress', 'handoff'} <= {m['type'] for m in messages}


def test_modifying_bus_reply_changes_frontend_action_and_fails_validation(client, monkeypatch):
    bus = client.app.state.engine.communication
    original = bus.send

    async def change_reply(project_id, sender, value):
        if value.type == 'reply':
            payload = json.loads(value.content)
            payload['endpoint'] = '/api/changed-by-message'
            value = value.model_copy(update={'content': json.dumps(payload)})
        return await original(project_id, sender, value)

    monkeypatch.setattr(bus, 'send', change_reply)
    response = client.post('/api/collaboration-demo').json()
    frontend = wait_task(client, response['tasks'][1]['id'], 'completed')['result']
    testing = wait_task(client, response['tasks'][2]['id'], 'failed')
    assert frontend['request']['url'] == '/api/changed-by-message'
    assert 'Calculator validation failed' in testing['error']


def test_request_timeout_and_cancelled_wait_cleanup(client):
    pid = project(client)
    item = create_task(client, pid, workflow='calculator_frontend', agent_id='nova', collaboration={'peer_agent_id': 'atlas', 'timeout_seconds': 0.1})
    result = wait_task(client, item['id'], 'failed')
    assert 'Communication timeout' in result['error']
    assert client.get('/api/communication/waiting').json() == []
    waiting = create_task(client, pid, workflow='calculator_frontend', agent_id='nova', collaboration={'peer_agent_id': 'atlas', 'timeout_seconds': 30})
    deadline = time.monotonic() + 2
    while not client.get('/api/communication/waiting').json() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert client.get('/api/communication/waiting').json()[0]['task_id'] == waiting['id']
    assert client.patch('/api/agents/nova', json={'enabled': False}).status_code == 409
    started = time.monotonic()
    assert client.post(f'/api/tasks/{waiting["id"]}/cancel').status_code == 200
    assert time.monotonic() - started < 1
    assert client.get('/api/communication/waiting').json() == []


def test_messages_inboxes_context_and_dependencies_survive_restart(tmp_path):
    path = tmp_path / 'persistent.db'
    with TestClient(create_app(path)) as first:
        pid = project(first)
        message = first.post(f'/api/projects/{pid}/messages', json={'recipient': 'nova', 'content': 'Remember this after restart', 'idempotency_key': 'persist'}).json()
        first.put(f'/api/projects/{pid}/context', json={'key': 'decision', 'kind': 'decision', 'summary': 'Persisted choice', 'value': 'small interface'})
        first.patch('/api/agents/nova', json={'enabled': False})
        parent = create_task(first, pid)
        child = create_task(first, pid, 'testing', depends_on=[parent['id']])
    with TestClient(create_app(path)) as second:
        assert second.get('/api/messages', params={'project_id': pid}).json()[0]['id'] == message['id']
        assert 'decision' in [e['key'] for e in second.get(f'/api/projects/{pid}/context').json()['entries']]
        assert second.get(f'/api/tasks/{child["id"]}').json()['depends_on'] == [parent['id']]
        channel = second.app.state.engine.communication.channel(pid, 'nova')
        assert call(second, channel.receive, timeout=0.5)['id'] == message['id']
    with TestClient(create_app(path)) as third:
        with pytest.raises(TimeoutError):
            call(third, third.app.state.engine.communication.channel(pid, 'nova').receive, timeout=0.03)
