import { useState } from 'react'
import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import EnginePanel from './EnginePanel'
import { type Agent, type Task } from './api'

let agents: Agent[]
let tasks: Task[]
let failure: string
const makeTask = (changes: Partial<Task> = {}): Task => ({ id: 't1', title: 'Test mission', prompt: 'Saved instructions', capability: 'frontend', project_id: null, requested_agent_id: null, agent_id: 'nova', status: 'running', progress: 20, message: 'SIMULATED: preparing', error: null, result: null, attempts: 1, max_attempts: 3, duration_seconds: 6, failure_mode: 'none', created_at: '2026-01-01', started_at: '2026-01-01', finished_at: null, ...changes })
const fetchMock = vi.fn(async (url: string, options?: RequestInit) => {
  if (failure) return { ok: false, status: 409, json: async () => ({ detail: failure }) }
  let result: unknown = url === '/api/providers' ? [] : {}
  const body = options?.body ? JSON.parse(options.body as string) : {}
  if (url === '/api/agents') { const agent: Agent = { id: 'custom', ...body, status: body.enabled ? 'idle' : 'disabled', simulated: true }; agents = [...agents, agent]; result = agent }
  else if (url.startsWith('/api/agents/')) { agents = agents.map(a => a.id === url.split('/')[3] ? { ...a, ...body, status: body.enabled === false ? 'disabled' : 'idle' } : a); result = agents[0] }
  else if (url === '/api/tasks') { const task = makeTask({ ...body, agent_id: null, status: 'queued', attempts: 0, progress: 0 }); tasks = [task]; result = task }
  else if (url === '/api/demo') { tasks = ['frontend', 'backend', 'database', 'testing'].map((capability, index) => makeTask({ id: `demo${index}`, title: `Demo · ${capability}`, capability })); result = tasks }
  else if (url.endsWith('/cancel')) { tasks = tasks.map(t => ({ ...t, status: 'cancelled', message: 'SIMULATED: cancelled by user' })); result = tasks[0] }
  else if (url.endsWith('/retry')) { tasks = tasks.map(t => ({ ...t, status: 'queued', progress: 0 })); result = tasks[0] }
  else if (url.endsWith('/assignment')) { tasks = tasks.map(t => ({ ...t, requested_agent_id: body.agent_id })); result = tasks[0] }
  else if (url.startsWith('/api/tasks/')) result = { ...tasks[0], history: [{ attempt: 1, agent_id: 'nova', status: 'failed', error: 'Controlled failure', result: null }, { attempt: 2, agent_id: 'nova', status: 'completed', error: null, result: { simulated: true, summary: 'Simulated result' } }] }
  return { ok: true, status: 200, json: async () => result }
})
beforeEach(() => {
  agents = [{ id: 'nova', name: 'Nova', capabilities: ['frontend'], enabled: true, provider: 'simulated', status: 'idle', simulated: true }, { id: 'atlas', name: 'Atlas', capabilities: ['backend'], enabled: true, provider: 'simulated', status: 'idle', simulated: true }]
  tasks = []; failure = ''; fetchMock.mockClear(); vi.stubGlobal('fetch', fetchMock)
})
function Wrapper({ view }: { view: 'Agents' | 'Tasks' }) {
  const [data, setData] = useState({ agents, tasks })
  return <EnginePanel view={view} {...data} projects={[]} refresh={async () => { setData({ agents: [...agents], tasks: [...tasks] }) }}/>
}

test('real task form sends explicit provider and bounded execution options',async()=>{
  render(<Wrapper view="Tasks"/>)
  await userEvent.click(screen.getByRole('button',{name:'New task'}))
  await userEvent.selectOptions(screen.getByLabelText('Execution provider'),'codex')
  const form=within(screen.getByRole('form',{name:'New real CLI task'}))
  fireEvent.change(form.getByLabelText('Task title'),{target:{value:'Real code task'}})
  fireEvent.change(form.getByLabelText('Maximum CLI turns'),{target:{value:'3'}})
  await userEvent.click(form.getByRole('button',{name:'Create & queue task'}))
  expect(fetchMock).toHaveBeenCalledWith('/api/tasks',expect.objectContaining({method:'POST',body:expect.stringContaining('"execution_provider":"codex"')}))
  const call=fetchMock.mock.calls.find(([url])=>url==='/api/tasks')!
  const body=JSON.parse(call[1]!.body as string)
  expect(body.real_options).toEqual({max_turns:3,max_tokens:100000,timeout_seconds:300})
  expect(body.file_changes).toEqual([])
})

test('antigravity provider option and Codex ↔ Antigravity collaboration request', async () => {
  render(<Wrapper view="Tasks"/>)
  await userEvent.click(screen.getByRole('button', { name: 'New task' }))
  await userEvent.selectOptions(screen.getByLabelText('Execution provider'), 'antigravity')
  const form = within(screen.getByRole('form', { name: 'New real CLI task' }))
  fireEvent.change(form.getByLabelText('Task title'), { target: { value: 'Antigravity task' } })
  await userEvent.click(form.getByRole('button', { name: 'Create & queue task' }))
  expect(fetchMock).toHaveBeenCalledWith('/api/tasks', expect.objectContaining({ method: 'POST', body: expect.stringContaining('"execution_provider":"antigravity"') }))
  await userEvent.click(screen.getByRole('button', { name: 'Codex ↔ Antigravity' }))
  expect(fetchMock).toHaveBeenCalledWith('/api/real-demo', expect.objectContaining({
    method: 'POST',
    body: JSON.stringify({ first_provider: 'codex', second_provider: 'antigravity' }),
  }))
})

test('register, configure, disable and enable agents', async () => {
  const user = userEvent.setup()
  render(<Wrapper view="Agents"/>)
  await user.click(screen.getByRole('button', { name: 'Register agent' }))
  let form = within(screen.getByRole('form', { name: 'Agent configuration' }))
  await user.type(form.getByLabelText('Agent name'), 'New mind')
  await user.click(form.getByRole('button', { name: 'Save agent' }))
  expect(await screen.findByRole('button', { name: 'Configure New mind' })).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Configure New mind' }))
  form = within(screen.getByRole('form', { name: 'Agent configuration' }))
  await user.clear(form.getByLabelText('Agent name'))
  await user.type(form.getByLabelText('Agent name'), 'Updated mind')
  await user.click(form.getByRole('button', { name: 'Save agent' }))
  await user.click(await screen.findByRole('button', { name: 'Disable Updated mind' }))
  await user.click(await screen.findByRole('button', { name: 'Enable Updated mind' }))
  expect(await screen.findByRole('button', { name: 'Disable Updated mind' })).toBeEnabled()
})

test('task creation includes capability, assignment and failure settings', async () => {
  const user = userEvent.setup()
  render(<Wrapper view="Tasks"/>)
  expect(screen.getByText('No simulated tasks yet')).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'New task' }))
  const form = within(screen.getByRole('form', { name: 'New simulated task' }))
  await user.type(form.getByLabelText('Task title'), 'Backend work')
  await user.selectOptions(form.getByLabelText('Required capability'), 'backend')
  expect(within(form.getByLabelText('Assigned agent')).queryByRole('option', { name: /Nova/ })).not.toBeInTheDocument()
  await user.selectOptions(form.getByLabelText('Assigned agent'), 'atlas')
  await user.selectOptions(form.getByLabelText('Controlled failure'), 'once')
  await user.click(form.getByRole('button', { name: 'Create & queue task' }))
  expect(await screen.findByRole('heading', { name: 'Backend work' })).toBeVisible()
  expect(fetchMock).toHaveBeenCalledWith('/api/tasks', expect.objectContaining({ method: 'POST', body: expect.stringContaining('"failure_mode":"once"') }))
  const request = JSON.parse(fetchMock.mock.calls.find(([url]) => url === '/api/tasks')![1]!.body as string)
  expect(request).toMatchObject({ capability: 'backend', agent_id: 'atlas' })
})

test('running progress, cancellation and manual retry controls', async () => {
  const user = userEvent.setup()
  tasks = [makeTask()]
  render(<Wrapper view="Tasks"/>)
  expect(screen.getByRole('progressbar', { name: 'Progress for Test mission' })).toHaveAttribute('value', '20')
  await user.click(screen.getByRole('button', { name: 'Cancel task' }))
  expect(await screen.findByText('SIMULATED: cancelled by user')).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Retry task' }))
  expect(await screen.findByRole('button', { name: 'Execute' })).toBeVisible()
  await user.selectOptions(screen.getByLabelText('Assign Test mission'), 'nova')
  expect(fetchMock).toHaveBeenCalledWith('/api/tasks/t1/assignment', expect.objectContaining({ method: 'PATCH' }))
})

test('retry limit, structured result and preserved attempt history', async () => {
  tasks = [makeTask({ status: 'failed', attempts: 3, error: 'Controlled failure' })]
  render(<Wrapper view="Tasks"/>)
  expect(screen.getByRole('button', { name: 'Attempt limit reached' })).toBeDisabled()
  await userEvent.click(screen.getByRole('button', { name: 'Inspect result & history' }))
  expect(await screen.findByText('Saved instructions')).toBeVisible()
  expect(screen.getByText('#1 · Nova · failed')).toBeVisible()
  expect(screen.getByText('#2 · Nova · completed')).toBeVisible()
  expect(screen.getByText(/"summary": "Simulated result"/)).toBeVisible()
})

test('one-click demo displays four simulated task progress bars', async () => {
  render(<Wrapper view="Tasks"/>)
  await userEvent.click(screen.getByRole('button', { name: 'Run simulated demo' }))
  expect(await screen.findAllByRole('progressbar')).toHaveLength(4)
  expect(screen.getByRole('button', { name: 'Run simulated demo' })).toBeDisabled()
  expect(fetchMock.mock.calls.filter(([url]) => url === '/api/demo')).toHaveLength(1)
})

test('management errors preserve input and show server detail', async () => {
  render(<Wrapper view="Agents"/>)
  await userEvent.click(screen.getByRole('button', { name: 'Register agent' }))
  fireEvent.change(screen.getByLabelText('Agent name'), { target: { value: 'Keep this' } })
  failure = 'Cancel the running task before configuring this agent'
  await userEvent.click(screen.getByRole('button', { name: 'Save agent' }))
  expect(await screen.findByRole('alert')).toHaveTextContent(failure)
  expect(screen.getByLabelText('Agent name')).toHaveValue('Keep this')
})
