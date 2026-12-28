"""Deterministic adapter/broker/process tests; these do NOT claim real model execution."""
import asyncio
import json
import os
from pathlib import Path
import sys
import time
import pytest
from fastapi.testclient import TestClient
from backend.agent_protocol import AgentTurn, RealOptions, strict_schema
from backend.database import connect
from backend.main import create_app
from backend.providers import ProviderError
from backend.real_process import ProcessRunner, redact
from backend.real_providers import CLIAdapter, command_for, authentication_state
from test_workspace import repository, bind, wait, workspace


@pytest.fixture
def actual_api(tmp_path):
    with TestClient(create_app(tmp_path/'app.db', authorized_roots=[tmp_path])) as client:
        registry=client.app.state.engine.providers
        registry.items['codex'].update(available=True,authenticated=True,status='ready',_command=['fixture-only'])
        project, repo=bind(client,repository(tmp_path/'repo'))
        agent=client.post('/api/agents',json={'name':'Protocol test agent','provider':'codex','capabilities':['frontend']}).json()
        yield client,project,agent,repo


def response(**value):
    return AgentTurn(status='complete',summary='Public result',files=value.get('files',[]),messages=value.get('messages',[]),delegations=value.get('delegations',[]),wait_for_message=False)


def create(client, project, agent, **extra):
    result=client.post('/api/tasks',json={'title':'Real adapter protocol test','project_id':project['id'],'agent_id':agent['id'],'capability':'frontend','execution_provider':'codex',**extra})
    assert result.status_code==201,result.text
    return result.json()


def test_real_broker_uses_actual_git_workspace_and_reports_non_simulated(actual_api,monkeypatch):
    client,project,agent,repo=actual_api
    async def turn(*args): return response(files=[{'path':'generated.py','action':'write','content':'def add(a,b):\n    return a+b\n'}]),500
    monkeypatch.setattr(CLIAdapter,'turn',turn)
    task=create(client,project,agent,auto_submit=True)
    result=wait(client,task['id'])['result']
    assert result['simulated'] is False and result['provider']=='codex'
    assert result['reported_tokens']==500 and result['tests_executed'] is False
    ws=workspace(client,task['id'])
    assert Path(ws['path'],'generated.py').read_text().startswith('def add')
    assert client.get('/api/contributions').json()[0]['status']=='pending'
    assert not Path(repo['path'],'generated.py').exists()


def test_token_limit_rejects_actions_before_writing(actual_api,monkeypatch):
    client,project,agent,_=actual_api
    async def turn(*args): return response(files=[{'path':'forbidden.txt','action':'write','content':'never apply'}]),2000
    monkeypatch.setattr(CLIAdapter,'turn',turn)
    task=create(client,project,agent,real_options={'max_tokens':1000})
    result=wait(client,task['id'],'failed')
    assert 'token budget' in result['error']
    assert not Path(workspace(client,task['id'])['path'],'forbidden.txt').exists()


def test_turn_limit_preserves_unfinished_work(actual_api,monkeypatch):
    client,project,agent,_=actual_api
    async def turn(*args): return response(files=[{'path':'keep.txt','action':'write','content':'Retain this'}]).model_copy(update={'status':'continue'}),50
    monkeypatch.setattr(CLIAdapter,'turn',turn)
    task=create(client,project,agent,real_options={'max_turns':1})
    result=wait(client,task['id'],'failed')
    assert 'turn limit' in result['error']
    ws=workspace(client,task['id']);assert ws['status']=='retained' and Path(ws['path'],'keep.txt').exists()


def test_cross_project_message_action_is_rejected(actual_api,monkeypatch):
    client,project,agent,_=actual_api
    outsider=client.post('/api/agents',json={'name':'Outside','provider':'codex','capabilities':['frontend']}).json()
    async def turn(*args): return response(messages=[{'recipient':outsider['id'],'type':'direct','content':'Leak','correlation_id':None}]),50
    monkeypatch.setattr(CLIAdapter,'turn',turn)
    task=create(client,project,agent)
    assert 'authorized real project peer' in wait(client,task['id'],'failed')['error']


def test_real_task_rejects_scripted_simulation_and_missing_repository(actual_api):
    client,project,agent,_=actual_api
    base={'title':'Unsafe','project_id':project['id'],'agent_id':agent['id'],'capability':'frontend','execution_provider':'codex'}
    assert client.post('/api/tasks',json={**base,'file_changes':[{'path':'x','content':'fake'}]}).status_code==422
    assert client.post('/api/tasks',json={**base,'project_id':None}).status_code==422
    assert client.post('/api/tasks',json={**base,'real_options':{'max_turns':1000}}).status_code==422


def test_real_process_stream_timeout_and_secret_redaction(actual_api,tmp_path):
    client,project,agent,_=actual_api
    # A queued task supplies durable FK ownership; this fixture runs Python, not an AI provider.
    client.patch(f'/api/agents/{agent["id"]}',json={'enabled':False})
    task=create(client,project,agent); task['attempts']=1
    runner=ProcessRunner(tmp_path/'app.db');events=[]
    async def event(value):events.append(value)
    async def check():
        await runner.run([sys.executable,'-c','print(\'{"type":"public"}\')'],'',tmp_path,task,1,10,event,'test-fixture')
        with pytest.raises(ProviderError,match='timeout'):
            await runner.run([sys.executable,'-c','import time;time.sleep(20)'],'',tmp_path,task,2,0.2,event,'test-fixture')
    asyncio.run(check())
    assert events==[{'type':'public'}]
    with connect(tmp_path/'app.db') as db:
        states=[r['status'] for r in db.execute('SELECT status FROM provider_runs ORDER BY turn')]
    assert states==['completed','failed']
    assert 'secret-token' not in redact('access_token=secret-token')


def test_required_schema_and_limits():
    schema=strict_schema()
    assert set(schema['required'])==set(schema['properties'])
    assert schema['additionalProperties'] is False
    with pytest.raises(ValueError): RealOptions(max_delegations=100)
    with pytest.raises(ValueError): AgentTurn.model_validate({'status':'complete','summary':'Missing required actions'})


def test_delegated_peer_review_is_consumed_and_changes_subsequent_code(actual_api,monkeypatch):
    client,project,agent,_=actual_api
    peer=client.post('/api/agents',json={'name':'Reviewer','provider':'codex','capabilities':['testing']}).json()
    assert client.post(f'/api/projects/{project["id"]}/agents',json={'agent_id':peer['id']}).status_code in (200,201)
    async def turn(self,prompt,task,number,*args):
        if task['parent_task_id']:
            return response(files=[{'path':'review.txt','action':'write','content':'Reviewed code'}],messages=[{'recipient':agent['id'],'type':'direct','content':'Review finding: change answer to 2','correlation_id':None}]),50
        if number==1:
            item=response(files=[{'path':'answer.py','action':'write','content':'answer = 1\n'}],delegations=[{'agent_id':peer['id'],'title':'Review answer','prompt':'Review the supplied answer=1 and recommend a correction','capability':'testing'}])
            return item.model_copy(update={'status':'continue','wait_for_message':True}),50
        assert 'change answer to 2' in prompt
        return response(files=[{'path':'answer.py','action':'write','content':'answer = 2\n'}]),50
    monkeypatch.setattr(CLIAdapter,'turn',turn)
    task=create(client,project,agent,auto_submit=True,real_options={'response_timeout':10})
    result=wait(client,task['id'],timeout=20)['result']
    assert len(result['delegated_task_ids'])==1 and result['received_message_ids']
    child=wait(client,result['delegated_task_ids'][0],timeout=10)
    assert child['parent_task_id']==task['id'] and child['real_options']['max_delegations']==0
    ws=workspace(client,task['id'])
    assert Path(ws['path'],'answer.py').read_text()=='answer = 2\n'


def test_reply_spoofing_rejected_and_credentials_redacted(actual_api,monkeypatch):
    client,project,agent,_=actual_api
    async def turn(*args):return response(messages=[{'recipient':'user','type':'reply','correlation_id':'unreceived-question','content':'Spoof'}]),50
    monkeypatch.setattr(CLIAdapter,'turn',turn)
    task=create(client,project,agent)
    assert 'question actually received' in wait(client,task['id'],'failed')['error']
    assert 'abcdef' not in redact('{"access_token": "abcdef"}')


def test_existing_delegations_cannot_be_repeated_after_manual_retry(actual_api,monkeypatch):
    client,project,agent,_=actual_api
    task=create(client,project,agent,real_options={'max_delegations':0})
    # Final task execution remains a protocol fixture, never a real AI claim.
    async def turn(*args):
        return response(delegations=[{'agent_id':agent['id'],'title':'Loop','prompt':'Repeat','capability':'frontend'}]),50
    monkeypatch.setattr(CLIAdapter,'turn',turn)
    failure=wait(client,task['id'],'failed')
    assert 'Delegation budget' in failure['error']


def test_manual_retry_recovers_code_and_existing_peer_review_without_duplicate_child(actual_api,monkeypatch):
    client,project,agent,_=actual_api
    peer=client.post('/api/agents',json={'name':'Recovery reviewer','provider':'codex','capabilities':['testing']}).json()
    client.post(f'/api/projects/{project["id"]}/agents',json={'agent_id':peer['id']})
    async def turn(self,prompt,task,number,*args):
        if task['parent_task_id']:
            return response(messages=[{'recipient':agent['id'],'type':'direct','content':'Review complete: use answer 2','correlation_id':None}]),50
        if task['attempts']==1:
            if number==1:
                item=response(files=[{'path':'answer.py','action':'write','content':'answer = 1\n'}],delegations=[{'agent_id':peer['id'],'title':'Recoverable review','prompt':'Review answer=1','capability':'testing'}])
                return item.model_copy(update={'status':'continue','wait_for_message':True}),50
            raise ProviderError('Test-only disconnect after receiving peer review')
        context=json.loads(prompt.split('\n',1)[1])
        assert len(context['existing_delegations'])==1
        assert context['retained_previous_attempt_files']['answer.py']=='answer = 1\n'
        return response(files=[{'path':'answer.py','action':'write','content':'answer = 2\n'}]),50
    monkeypatch.setattr(CLIAdapter,'turn',turn)
    task=create(client,project,agent,real_options={'response_timeout':10,'max_delegations':1})
    wait(client,task['id'],'failed',timeout=20)
    children=[t for t in client.get('/api/tasks').json() if t['parent_task_id']==task['id']]
    assert len(children)==1
    wait(client,children[0]['id'],timeout=10)
    assert client.post('/api/tasks/'+task['id']+'/retry').status_code==200
    result=wait(client,task['id'],timeout=15)
    assert result['result']['delegated_task_ids']==[children[0]['id']]
    assert len([t for t in client.get('/api/tasks').json() if t['parent_task_id']==task['id']])==1


@pytest.mark.parametrize('name,code,output,error,expected',[
    ('codex',0,'','Logged in using ChatGPT',True),
    ('codex',1,'','Not logged in',False),
    ('claude',0,'{"loggedIn":true}','',True),
    ('claude',1,'{"loggedIn":false}','',False),
    ('antigravity',0,'Signed in as user@example.com (Google OAuth).','',True),
    ('antigravity',1,'Not signed in','',False),
])
def test_authentication_status_parsing(name,code,output,error,expected):
    assert authentication_state(name,code,output,error) is expected


def test_authentication_inspection_failure_is_not_mislabeled_signed_out():
    with pytest.raises(ProviderError,match='Cannot verify'):
        authentication_state('codex',1,'','Access is denied')
