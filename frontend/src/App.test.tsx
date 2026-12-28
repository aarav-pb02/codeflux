import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from './App'
import { api, type Project } from './api'

let projects: Project[]
let socket: FakeSocket
let fail = ''
class FakeSocket {
  onopen: (() => void) | null = null
  onclose: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  onerror: (() => void) | null = null
  constructor() { socket = this }
  close() {}
}
const fetchMock = vi.fn(async (url: string, options?: RequestInit) => {
  if (fail) return { ok: false, status: 500, json: async () => ({ detail: fail }) }
  let data: unknown
  const method = options?.method || 'GET'
  if (url === '/api/projects' && method === 'GET') data = [...projects]
  else if (url === '/api/projects' && method === 'POST') {
    const project = { ...JSON.parse(options!.body as string), id: 'p1', created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z' }
    projects.push(project); data = project
  } else if (method === 'PATCH') { projects[0] = { ...projects[0], ...JSON.parse(options!.body as string) }; data = projects[0] }
  else if (method === 'DELETE') { projects = []; return { ok: true, status: 204 } }
  else if (url === '/api/health') data = { status: 'ok' }
  else if (url === '/api/workspace/config') data = { git: { available: true, version: 'git test' }, authorized_roots: [], integration_policy: 'Explicit approval' }
  else if (url === '/api/agents') data = [{ id: 'atlas', name: 'Atlas', capabilities: ['backend'], status: 'idle', provider: 'simulated', enabled: true, simulated: true }]
  else data = []
  return { ok: true, status: 200, json: async () => data }
})
beforeEach(() => { projects = []; fail = ''; fetchMock.mockClear(); vi.stubGlobal('fetch', fetchMock); vi.stubGlobal('WebSocket', FakeSocket) })

test('empty state, health, simulations and workspace navigation', async () => {
  render(<App />)
  expect(screen.getByRole('status')).toHaveTextContent('Loading')
  expect(await screen.findByText('Your next idea belongs here')).toBeVisible()
  expect(screen.getByText('Simulated')).toBeVisible()
  expect(await screen.findByText('Local backend healthy')).toBeVisible()
  await userEvent.click(screen.getByRole('button', { name: 'Files' }))
  expect(await screen.findByText('No projects yet')).toBeVisible()
  expect(screen.getByRole('button', { name: 'Run real Git demo' })).toBeEnabled()
})

test('create, edit and delete a project through the dashboard', async () => {
  const user = userEvent.setup()
  render(<App />)
  await screen.findByText('Your next idea belongs here')
  await user.click(screen.getByRole('button', { name: 'New project' }))
  let dialog = within(screen.getByRole('dialog'))
  await user.type(dialog.getByLabelText('Name'), 'Mission')
  await user.type(dialog.getByLabelText('Project prompt'), 'Build a tool')
  await user.click(dialog.getByRole('button', { name: 'Create project' }))
  await user.click(await screen.findByRole('button', { name: 'Manage Mission' }))
  dialog = within(screen.getByRole('dialog'))
  expect(dialog.getByLabelText('Project prompt')).toHaveValue('Build a tool')
  await user.clear(dialog.getByLabelText('Name'))
  await user.type(dialog.getByLabelText('Name'), 'Renamed')
  await user.selectOptions(dialog.getByLabelText('Status'), 'active')
  await user.click(dialog.getByRole('button', { name: 'Save changes' }))
  await user.click(await screen.findByRole('button', { name: 'Manage Renamed' }))
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Delete' }))
  expect(await screen.findByText('Your next idea belongs here')).toBeVisible()
})

test('actual load errors and retry', async () => {
  fail = 'Database unavailable'
  render(<App />)
  expect(await screen.findByRole('alert')).toHaveTextContent('500: Database unavailable')
  fail = ''
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }))
  expect(await screen.findByText('Your next idea belongs here')).toBeVisible()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
})

test('save failure keeps input and dialog open', async () => {
  render(<App />)
  await screen.findByText('Your next idea belongs here')
  await userEvent.click(screen.getByRole('button', { name: 'New project' }))
  const dialog = within(screen.getByRole('dialog'))
  await userEvent.type(dialog.getByLabelText('Name'), 'Keep me')
  fail = 'Disk full'
  await userEvent.click(dialog.getByRole('button', { name: 'Create project' }))
  expect(await dialog.findByRole('alert')).toHaveTextContent('Disk full')
  expect(dialog.getByLabelText('Name')).toHaveValue('Keep me')
})

test('websocket activity reloads data; search filters projects', async () => {
  render(<App />)
  await screen.findByText('Your next idea belongs here')
  projects.push({ id: 'external', name: 'External mission', description: '', prompt: '', status: 'draft', created_at: '2026-01-01', updated_at: '2026-01-01' })
  socket.onmessage?.({ data: JSON.stringify({ type: 'project.created' }) })
  expect(await screen.findByRole('button', { name: 'Manage External mission' })).toBeVisible()
  await userEvent.click(screen.getByRole('button', { name: /Projects/ }))
  fireEvent.change(screen.getByRole('textbox', { name: 'Search projects' }), { target: { value: 'missing' } })
  expect(screen.getByText('No matching projects')).toBeVisible()
})

test('escape closes dialog and restores focus', async () => {
  render(<App />)
  await screen.findByText('Your next idea belongs here')
  const open = screen.getByRole('button', { name: 'New project' })
  await userEvent.click(open)
  expect(screen.getByLabelText('Name')).toHaveFocus()
  await userEvent.keyboard('{Escape}')
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(open).toHaveFocus()
})

test('API presents validation detail', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 422, json: async () => ({ detail: [{ loc: ['body', 'name'], msg: 'Field required' }] }) })))
  await expect(api('/projects')).rejects.toThrow('422: name: Field required')
})
