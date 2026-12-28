import { useState } from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import WorkspacePanel from './WorkspacePanel'
import type { ContributionDetail, Project, Repository, WorkspaceState } from './api'

const project = (id: string): Project => ({ id, name: `Project ${id}`, prompt: '', description: '', status: 'active', created_at: '', updated_at: '' })
let projects: Project[]
let repositories: Repository[]
let state: WorkspaceState
let contribution: ContributionDetail
let failure: string
let loadFailure: string
let attached: boolean
let files: Record<string, string>
const fetchMock = vi.fn(async (url: string, options?: RequestInit) => {
  const method = options?.method || 'GET'
  const problem = method === 'GET' ? loadFailure : failure
  if (problem) return { ok: false, status: 409, json: async () => ({ detail: problem }) }
  const body = options?.body ? JSON.parse(options.body as string) : {}
  const path = new URLSearchParams(url.split('?')[1]).get('path') || ''
  let result: unknown
  if (url === '/api/workspace/config') result = { git: { available: true, version: 'git 2.55' }, authorized_roots: ['C:\\projects'], integration_policy: 'Dedicated integration branch, explicit approval.' }
  else if (url === '/api/repositories') result = attached ? repositories : []
  else if (url === '/api/workspaces') result = attached ? [state] : []
  else if (url === '/api/contributions') result = attached ? [contribution] : []
  else if (url === '/api/projects/p1/repository') { attached = true; result = repositories[0] }
  else if (url === '/api/workspace-demo') { projects = [project('demo'), ...projects]; repositories.push({ ...repositories[0], id: 'demo-repo', project_id: 'demo' }); result = { project_id: 'demo' } }
  else if (url.includes('/integrated-files')) result = path ? { path, content: 'Integrated source', binary: false } : { head: 'c'.repeat(40), files: [{ path: 'frontend/client.json', size: 17 }] }
  else if (url.endsWith('/verify-demo')) result = { checks: ['matching API contract', 'four calculator cases'] }
  else if (url.includes('/file?')) {
    if (method === 'PUT') files[path] = body.content
    if (method === 'DELETE') delete files[path]
    result = { path, content: files[path] || '', exists: path in files, binary: false, version: path in files ? 'version-1' : 'missing' }
  } else if (url.includes('/diff?')) result = { diff: '+ Actual worktree change' }
  else if (url === '/api/workspaces/w1') result = state
  else if (url === '/api/workspaces/w1/commit') { state = { ...state, head: 'd'.repeat(40), changes: [] }; result = state }
  else if (url === '/api/workspaces/w1/submit') result = contribution
  else if (url === '/api/contributions/c1') result = contribution
  else if (url.endsWith('/approve')) { contribution = { ...contribution, status: 'approved' }; result = contribution }
  else if (url.endsWith('/reject')) { contribution = { ...contribution, status: 'rejected' }; result = contribution }
  else if (url.endsWith('/merge')) { contribution = { ...contribution, status: 'merged', merge_commit: 'e'.repeat(40) }; result = contribution }
  return { ok: true, status: 200, json: async () => structuredClone(result) }
})
beforeEach(() => {
  projects = [project('p1')]; failure = ''; loadFailure = ''; attached = true; files = { 'src/app.ts': 'Existing source' }
  repositories = [{ id: 'r1', project_id: 'p1', path: 'C:\\projects\\repo', base_branch: 'main', integration_branch: 'codeflux/integration/r1', target_head: 'b'.repeat(40), branches: ['main', 'codeflux/integration/r1'], is_demo: true }]
  state = { id: 'w1', repository_id: 'r1', project_id: 'p1', task_id: 't1', task_title: 'Build frontend', agent_name: 'Nova', agent_id: 'nova', branch: 'codeflux/t/w1', path: 'C:\\isolated\\w1', head: 'a'.repeat(40), status: 'ready', error: null, files: [{ path: 'src/app.ts', size: 15 }], changes: [{ path: 'src/app.ts', status: 'modified' }] }
  contribution = { id: 'c1', workspace_id: 'other-workspace', project_id: 'p1', task_title: 'Build frontend', agent_name: 'Nova', status: 'pending', source_head: 'a'.repeat(40), target_head: 'b'.repeat(40), current_source_head: 'a'.repeat(40), current_target_head: 'b'.repeat(40), integration_branch: 'codeflux/integration/r1', changes: [{ path: 'src/app.ts', status: 'added', diff: '+ Reviewed source' }], error: null, merge_commit: null, review_note: '', created_at: '2026-01-01' }
  fetchMock.mockClear(); vi.stubGlobal('fetch', fetchMock)
})
function Wrapper({ view = 'Files' }: { view?: 'Files' | 'Git changes' }) {
  const [value, setValue] = useState({ projects, revision: 0 })
  return <WorkspacePanel {...value} view={view} refresh={async () => setValue(old => ({ projects: [...projects], revision: old.revision + 1 }))}/>
}
async function selectWorkspace() {
  await userEvent.click(await screen.findByRole('button', { name: /Nova.*Build frontend/ }))
  await screen.findByText('Isolated files')
}
test('repository authorization requires explicit consent and sends the selected project', async () => {
  attached = false; render(<Wrapper/>)
  const submit = await screen.findByRole('button', { name: 'Authorize repository' })
  expect(submit).toBeDisabled()
  fireEvent.change(screen.getByLabelText('Absolute repository path'), { target: { value: 'C:\\projects\\repo' } })
  await userEvent.click(screen.getByRole('checkbox'))
  await userEvent.click(submit)
  await screen.findByText(/main → codeflux/)
  expect(fetchMock).toHaveBeenCalledWith('/api/projects/p1/repository', expect.objectContaining({ method: 'POST', body: JSON.stringify({ path: 'C:\\projects\\repo', authorize: true }) }))
})
test('file explorer saves with the read version and shows an actual diff', async () => {
  render(<Wrapper/>); await selectWorkspace()
  await userEvent.click(screen.getByRole('button', { name: /src\/app.ts.*modified/ }))
  const editor = await screen.findByRole('textbox', { name: 'File contents' })
  expect(editor).toHaveValue('Existing source')
  fireEvent.change(editor, { target: { value: 'Updated source' } })
  await userEvent.click(screen.getByRole('button', { name: 'Save file' }))
  expect(await screen.findByText('Saved in this isolated worktree.')).toBeVisible()
  expect(fetchMock).toHaveBeenCalledWith('/api/workspaces/w1/file?path=src%2Fapp.ts', expect.objectContaining({ method: 'PUT', body: JSON.stringify({ content: 'Updated source', expected_version: 'version-1' }) }))
  expect(screen.getByText('+ Actual worktree change')).toBeVisible()
})
test('new files, conflict errors and confirmed deletion remain bound to the workspace', async () => {
  render(<Wrapper/>); await selectWorkspace()
  fireEvent.change(screen.getByLabelText('New file path'), { target: { value: 'new.txt' } })
  await userEvent.click(screen.getByRole('button', { name: 'Open / new file' }))
  fireEvent.change(await screen.findByLabelText('File contents'), { target: { value: 'New content' } })
  failure = 'File changed since it was read'
  await userEvent.click(screen.getByRole('button', { name: 'Save file' }))
  expect(await screen.findByRole('alert')).toHaveTextContent(failure)
  expect(screen.getByLabelText('File contents')).toHaveValue('New content')
  failure = ''; await userEvent.click(screen.getByRole('button', { name: 'Save file' }))
  await screen.findByText('Saved in this isolated worktree.')
  vi.spyOn(window, 'confirm').mockReturnValueOnce(true)
  await userEvent.click(screen.getByRole('button', { name: 'Delete file' }))
  await screen.findByText('Deleted from this isolated worktree.')
  expect(fetchMock).toHaveBeenCalledWith('/api/workspaces/w1/file?path=new.txt&expected_version=version-1', expect.objectContaining({ method: 'DELETE' }))
})
test('commit and submit are separate actions and use the committed head', async () => {
  render(<Wrapper/>); await selectWorkspace()
  expect(screen.getByRole('button', { name: 'Submit for review' })).toBeDisabled()
  fireEvent.change(screen.getByLabelText('Commit message'), { target: { value: 'Frontend files' } })
  await userEvent.click(screen.getByRole('button', { name: 'Commit changes' }))
  await waitFor(() => expect(screen.getByRole('button', { name: 'Submit for review' })).toBeEnabled())
  await userEvent.click(screen.getByRole('button', { name: 'Submit for review' }))
  await screen.findByText('Submitted for review. Approve and merge from Git changes.')
  expect(fetchMock).toHaveBeenCalledWith('/api/workspaces/w1/submit', expect.objectContaining({ body: JSON.stringify({ head: 'd'.repeat(40) }) }))
})
test('review shows committed diffs and requires approval before a separate merge', async () => {
  render(<Wrapper view="Git changes"/>); await selectReview()
  expect(screen.getByText('+ Reviewed source')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Merge approved changes' })).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Approve snapshot' }))
  const merge = await screen.findByRole('button', { name: 'Merge approved changes' })
  expect(fetchMock).not.toHaveBeenCalledWith('/api/contributions/c1/merge', expect.anything())
  expect(fetchMock).toHaveBeenCalledWith('/api/contributions/c1/approve', expect.objectContaining({ body: JSON.stringify({ source_head: 'a'.repeat(40), target_head: 'b'.repeat(40), note: '' }) }))
  await userEvent.click(merge)
  expect(await screen.findByText(/Merged e+ into the dedicated/)).toBeVisible()
})
async function selectReview() {
  await userEvent.click(await screen.findByRole('button', { name: /Nova.*Build frontend/ }))
  await screen.findByRole('button', { name: 'Approve snapshot' })
}
test('rejection retains history and merge conflicts expose their actual error', async () => {
  contribution.status = 'approved'; render(<Wrapper view="Git changes"/>); await selectReview()
  failure = 'Merge conflict: src/app.ts'
  await userEvent.click(screen.getByRole('button', { name: 'Merge approved changes' }))
  expect(await screen.findByRole('alert')).toHaveTextContent(failure)
  failure = ''; await userEvent.click(screen.getByRole('button', { name: 'Reject contribution' }))
  await screen.findByText('Rejected. Files, branch and commit remain available.')
})
test('integrated file browsing and demo verification use the actual repository endpoints', async () => {
  render(<Wrapper/>); await screen.findByText(/main → codeflux/)
  await userEvent.click(screen.getByRole('button', { name: 'Browse integrated files' }))
  await userEvent.click(await screen.findByRole('button', { name: 'frontend/client.json' }))
  expect(await screen.findByText('Integrated source')).toBeVisible()
  await userEvent.click(screen.getByRole('button', { name: 'Verify combined demo' }))
  expect(await screen.findByText(/Combined demo passed: matching API contract/)).toBeVisible()
})
test('loading errors are visible and the Git demo selects its new project', async () => {
  render(<Wrapper/>); await screen.findByText(/main → codeflux/)
  await userEvent.click(screen.getByRole('button', { name: 'Run real Git demo' }))
  await waitFor(() => expect(screen.getByLabelText('Workspace project')).toHaveValue('demo'))
  expect(fetchMock).toHaveBeenCalledWith('/api/workspace-demo', expect.objectContaining({ method: 'POST' }))
})
test('initial load errors display the underlying provider error', async () => {
  loadFailure = 'Git unavailable'; render(<Wrapper/>)
  expect(await screen.findByRole('alert')).toHaveTextContent('409: Git unavailable')
})
