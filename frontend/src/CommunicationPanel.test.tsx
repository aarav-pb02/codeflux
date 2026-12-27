import { useState } from 'react'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import CommunicationPanel from './CommunicationPanel'
import { type Agent, type Message, type Project, type Task, type WaitingAgent } from './api'

const agents: Agent[] = [{ id: 'nova', name: 'Nova', capabilities: ['frontend'], status: 'idle', provider: 'simulated', enabled: true, simulated: true }, { id: 'atlas', name: 'Atlas', capabilities: ['backend'], status: 'idle', provider: 'simulated', enabled: true, simulated: true }]
let projects: Project[]
let messages: Message[]
let members: string[]
let mutationFailure = ''
let loadingFailure = ''
let tasks: Task[]
let waiting: WaitingAgent[]
const project = (id: string): Project => ({ id, name: `Project ${id}`, prompt: '', description: '', status: 'draft', created_at: '2026-01-01', updated_at: '2026-01-01' })
const message = (changes: Partial<Message> = {}): Message => ({ id: 'q1', sequence: 1, project_id: 'p1', sender: 'nova', recipient: 'atlas', type: 'question', content: 'What is the API contract?', timestamp: '2026-01-01T01:00:00Z', correlation_id: 'q1', ...changes })
const fetchMock = vi.fn(async (url: string, options?: RequestInit) => {
  const method = options?.method || 'GET'
  const fail = method === 'GET' ? loadingFailure : mutationFailure
  if (fail) return { ok: false, status: 409, json: async () => ({ detail: fail }) }
  const body = options?.body ? JSON.parse(options.body as string) : {}
  let result: unknown
  if (url === '/api/collaboration-demo') { projects = [project('demo'), ...projects]; result = { project_id: 'demo' } }
  else if (url.includes('/messages') && method === 'POST') { const sent = message({ ...body, id: 'new', sender: 'user', project_id: url.split('/')[3], correlation_id: body.correlation_id || 'new' }); messages = [...messages, sent]; result = sent }
  else if (url.startsWith('/api/messages?')) { const query = new URLSearchParams(url.split('?')[1]); result = messages.filter(m => m.project_id === query.get('project_id') && (!query.get('type') || m.type === query.get('type')) && (!query.get('agent_id') || [m.sender, m.recipient].includes(query.get('agent_id')!))) }
  else if (url.includes('/agents') && method === 'POST') { members = [...members, body.agent_id]; result = {} }
  else if (url.includes('/agents')) result = [...members]
  else if (url.includes('/communication/waiting')) result = waiting
  else if (url.includes('/context')) result = { project_id: 'p1', summary: 'Compact project context', entries: [{ key: 'interface', kind: 'contract', summary: 'Use numeric results', value: { endpoint: '/api/calculate' } }] }
  return { ok: true, status: 200, json: async () => result }
})
beforeEach(() => {
  projects = [project('p1')]; members = ['nova', 'atlas']; tasks = []; waiting = []
  messages = [message(), message({ id: 'r1', sequence: 2, sender: 'atlas', recipient: 'nova', type: 'reply', content: 'POST /api/calculate' })]
  mutationFailure = ''; loadingFailure = ''; fetchMock.mockClear(); vi.stubGlobal('fetch', fetchMock)
})
function Wrapper() {
  const [state, setState] = useState({ projects, revision: 0 })
  return <CommunicationPanel {...state} agents={agents} tasks={tasks} refresh={async () => setState(old => ({ projects: [...projects], revision: old.revision + 1 }))}/>
}

test('threads display real message fields and support filters', async () => {
  render(<Wrapper/>)
  expect(await screen.findByText('What is the API contract?')).toBeVisible()
  expect(screen.getByText('POST /api/calculate')).toBeVisible()
  expect(screen.getAllByText('THREAD q1 · SIMULATED')).toHaveLength(1)
  await userEvent.selectOptions(screen.getByLabelText('Filter messages by type'), 'reply')
  await waitFor(() => expect(screen.queryByText('What is the API contract?')).not.toBeInTheDocument())
  await userEvent.selectOptions(screen.getByLabelText('Filter messages by agent'), 'atlas')
  await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url.includes('agent_id=atlas') && url.includes('type=reply'))).toBe(true))
})

test('user messages use an idempotency key and update the conversation', async () => {
  render(<Wrapper/>)
  await screen.findByText('What is the API contract?')
  const form = within(screen.getByRole('form', { name: 'Send project message' }))
  await userEvent.selectOptions(form.getByLabelText('Recipient'), 'nova')
  await userEvent.type(form.getByLabelText('Message content'), 'Use accessible buttons')
  await userEvent.click(form.getByRole('button', { name: 'Send message' }))
  expect(await screen.findByText('Use accessible buttons')).toBeVisible()
  const request = JSON.parse(fetchMock.mock.calls.find(([url, options]) => url.endsWith('/messages') && options?.method === 'POST')![1]!.body as string)
  expect(request).toMatchObject({ recipient: 'nova', type: 'direct', content: 'Use accessible buttons' })
  expect(request.idempotency_key).toBeTruthy()
  expect(form.getByLabelText('Message content')).toHaveValue('')
})

test('errors preserve input and retry reuses the same delivery key', async () => {
  render(<Wrapper/>)
  await screen.findByText('What is the API contract?')
  const form = within(screen.getByRole('form', { name: 'Send project message' }))
  await userEvent.selectOptions(form.getByLabelText('Recipient'), 'nova')
  fireEvent.change(form.getByLabelText('Message content'), { target: { value: 'Keep this instruction' } })
  mutationFailure = 'Message delivery unavailable'
  await userEvent.click(form.getByRole('button', { name: 'Send message' }))
  expect(await screen.findByRole('alert')).toHaveTextContent(mutationFailure)
  expect(form.getByLabelText('Message content')).toHaveValue('Keep this instruction')
  mutationFailure = ''
  await userEvent.click(form.getByRole('button', { name: 'Send message' }))
  await screen.findByText('Keep this instruction')
  const requests = fetchMock.mock.calls.filter(([url, options]) => url.endsWith('/messages') && options?.method === 'POST').map(([, options]) => JSON.parse(options!.body as string))
  expect(requests[0].idempotency_key).toBe(requests[1].idempotency_key)
})

test('calculator demo creates and selects its new project', async () => {
  projects = []
  render(<Wrapper/>)
  expect(screen.getByText('Choose a project to communicate')).toBeVisible()
  await userEvent.click(screen.getByRole('button', { name: 'Run calculator collaboration' }))
  await waitFor(() => expect(screen.getByLabelText('Communication project')).toHaveValue('demo'))
  expect(await screen.findByRole('form', { name: 'Send project message' })).toBeVisible()
  expect(fetchMock.mock.calls.filter(([url]) => url === '/api/collaboration-demo')).toHaveLength(1)
})

test('user can reply to an agent question addressed to You', async () => {
  messages = [message({ recipient: 'user', content: 'Which layout should I use?' })]
  render(<Wrapper/>)
  await userEvent.click(await screen.findByRole('button', { name: 'Reply to Nova' }))
  const form = within(screen.getByRole('form', { name: 'Send project message' }))
  await userEvent.type(form.getByLabelText('Message content'), 'Compact layout')
  await userEvent.click(form.getByRole('button', { name: 'Send message' }))
  const request = JSON.parse(fetchMock.mock.calls.find(([url, options]) => url.endsWith('/messages') && options?.method === 'POST')![1]!.body as string)
  expect(request).toMatchObject({ type: 'reply', recipient: 'nova', correlation_id: 'q1' })
})

test('context editor validates JSON and persists a concise scoped decision', async () => {
  render(<Wrapper/>)
  await screen.findByText('Compact project context')
  await userEvent.click(screen.getByText('Add requirements, decision or interface contract'))
  const form = within(screen.getByRole('form', { name: 'Shared context editor' }))
  fireEvent.change(form.getByLabelText('Context key'), { target: { value: 'layout' } })
  fireEvent.change(form.getByLabelText('Concise summary'), { target: { value: 'Compact layout' } })
  fireEvent.change(form.getByLabelText('Context value (JSON)'), { target: { value: '{invalid' } })
  await userEvent.click(form.getByRole('button', { name: 'Save shared context' }))
  expect(await form.findByRole('alert')).toBeVisible()
  fireEvent.change(form.getByLabelText('Context value (JSON)'), { target: { value: '{"layout":"compact"}' } })
  await userEvent.click(form.getByRole('button', { name: 'Save shared context' }))
  await waitFor(() => expect(fetchMock.mock.calls.some(([url, options]) => url.endsWith('/context') && options?.method === 'PUT')).toBe(true))
})

test('live revision refreshes messages and shows waiting agents', async () => {
  const props = { projects, agents, tasks, refresh: async () => {} }
  const { rerender } = render(<CommunicationPanel {...props} revision={0}/>)
  await screen.findByText('What is the API contract?')
  messages = [...messages, message({ id: 'live', sequence: 3, type: 'progress', content: 'Live contract progress' })]
  waiting = [{ project_id: 'p1', agent_id: 'nova', agent_name: 'Nova', task_id: 't1', correlation_id: 'q1', timeout_seconds: 5, started_at: '2026-01-01' }]
  rerender(<CommunicationPanel {...props} revision={1}/>)
  expect(await screen.findByText('Live contract progress')).toBeVisible()
  expect(await screen.findByText('Waiting for a response · timeout 5s')).toBeVisible()
})

test('project filter isolates conversations', async () => {
  projects.push(project('p2'))
  messages.push(message({ id: 'other', project_id: 'p2', content: 'Second project only' }))
  render(<Wrapper/>)
  await screen.findByText('What is the API contract?')
  expect(screen.queryByText('Second project only')).not.toBeInTheDocument()
  await userEvent.selectOptions(screen.getByLabelText('Communication project'), 'p2')
  expect(await screen.findByText('Second project only')).toBeVisible()
  expect(screen.queryByText('What is the API contract?')).not.toBeInTheDocument()
})
