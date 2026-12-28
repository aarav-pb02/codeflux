import { useEffect, useRef, useState } from 'react'
import { FileCode, GitBranch, GitMerge, ShieldCheck } from 'lucide-react'
import { api, type Contribution, type ContributionDetail, type FileRecord, type Project, type Repository, type Workspace, type WorkspaceState } from './api'
import './workspace.css'

type Props = { view: 'Files' | 'Git changes'; projects: Project[]; revision: number; refresh: () => Promise<void> }
type Config = { git: { available: boolean; version?: string; error?: string }; authorized_roots: string[]; integration_policy: string }
const request = <T,>(path: string, options?: RequestInit) => api<T>(path, { ...options, signal: AbortSignal.timeout(60000) })
export default function WorkspacePanel({ view, projects, revision, refresh }: Props) {
  const [config, setConfig] = useState<Config | null>(null)
  const [repositories, setRepositories] = useState<Repository[]>([])
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [contributions, setContributions] = useState<Contribution[]>([])
  const [projectId, setProjectId] = useState('')
  const [workspaceId, setWorkspaceId] = useState('')
  const [state, setState] = useState<WorkspaceState | null>(null)
  const [file, setFile] = useState<FileRecord | null>(null)
  const [content, setContent] = useState('')
  const [diff, setDiff] = useState('')
  const [newPath, setNewPath] = useState('')
  const [repositoryPath, setRepositoryPath] = useState('')
  const [baseBranch, setBaseBranch] = useState('')
  const [authorized, setAuthorized] = useState(false)
  const [commitMessage, setCommitMessage] = useState('')
  const [reviewId, setReviewId] = useState('')
  const [review, setReview] = useState<ContributionDetail | null>(null)
  const [note, setNote] = useState('')
  const [integrated, setIntegrated] = useState<{ head: string; files: { path: string; size: number }[] } | null>(null)
  const [integratedFile, setIntegratedFile] = useState<{ path: string; content: string; binary: boolean } | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [pending, setPending] = useState(false)
  const [loading, setLoading] = useState(true)
  const fileRequest = useRef(0)
  const repository = repositories.find(r => r.project_id === projectId)
  const scopedWorkspaces = workspaces.filter(w => w.project_id === projectId)
  const scopedContributions = contributions.filter(c => c.project_id === projectId)
  const frozen = contributions.some(c => c.workspace_id === workspaceId && ['pending', 'approved', 'merging', 'merged', 'stale', 'conflict'].includes(c.status))

  useEffect(() => {
    let active = true
    void Promise.all([request<Config>('/workspace/config'), request<Repository[]>('/repositories'), request<Workspace[]>('/workspaces'), request<Contribution[]>('/contributions')]).then(([c, r, w, a]) => {
      if (!active) return
      setConfig(c); setRepositories(r); setWorkspaces(w); setContributions(a)
    }).catch(e => { if (active) setError(e.message) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [revision])
  useEffect(() => { if (!projects.some(p => p.id === projectId)) setProjectId(projects[0]?.id || '') }, [projects, projectId])
  useEffect(() => {
    setWorkspaceId(''); setReviewId(''); setReview(null); setState(null); setFile(null); setIntegrated(null); setIntegratedFile(null); setAuthorized(false); setRepositoryPath(''); setBaseBranch(''); setError(''); setNotice(''); fileRequest.current++
  }, [projectId])
  useEffect(() => {
    if (!workspaceId) { setState(null); return }
    let active = true
    void request<WorkspaceState>(`/workspaces/${workspaceId}`).then(value => { if (active) setState(value) }).catch(e => { if (active) setError(e.message) })
    return () => { active = false }
  }, [workspaceId, revision])
  useEffect(() => {
    if (!reviewId) { setReview(null); return }
    let active = true
    void request<ContributionDetail>(`/contributions/${reviewId}`).then(value => { if (active) setReview(value) }).catch(e => { if (active) setError(e.message) })
    return () => { active = false }
  }, [reviewId, revision])
  useEffect(() => {
    if (!file || !workspaceId) return
    let active = true
    void request<{ diff: string }>(`/workspaces/${workspaceId}/diff?path=${encodeURIComponent(file.path)}`).then(value => { if (active) setDiff(value.diff) }).catch(e => { if (active) setError(e.message) })
    return () => { active = false }
  }, [revision, workspaceId, file?.path])
  async function act(work: () => Promise<void>) {
    setPending(true); setError(''); setNotice('')
    try { await work(); await refresh() } catch (e) { setError((e as Error).message); await refresh() } finally { setPending(false) }
  }
  async function openFile(path: string) {
    const serial = ++fileRequest.current
    setFile(null); setDiff(''); setError('')
    try {
      const [value, change] = await Promise.all([request<FileRecord>(`/workspaces/${workspaceId}/file?path=${encodeURIComponent(path)}`), request<{ diff: string }>(`/workspaces/${workspaceId}/diff?path=${encodeURIComponent(path)}`)])
      if (serial !== fileRequest.current) return
      setFile(value); setContent(value.content); setDiff(change.diff)
    } catch (e) { if (serial === fileRequest.current) setError((e as Error).message) }
  }
  async function saveFile(remove = false) {
    if (!file) return
    const path = encodeURIComponent(file.path)
    const updated = await request<FileRecord>(`/workspaces/${workspaceId}/file?path=${path}${remove ? `&expected_version=${file.version}` : ''}`, { method: remove ? 'DELETE' : 'PUT', ...(remove ? {} : { body: JSON.stringify({ content, expected_version: file.version }) }) })
    setFile(updated); setContent(updated.content)
    setDiff((await request<{ diff: string }>(`/workspaces/${workspaceId}/diff?path=${path}`)).diff)
    setNotice(remove ? 'Deleted from this isolated worktree.' : 'Saved in this isolated worktree.')
  }
  async function inspectIntegration() {
    if (!repository) return
    setIntegrated(await request(`/repositories/${repository.id}/integrated-files`)); setIntegratedFile(null)
  }

  return <section className="workspace-panel">
    <div className="simulation-notice"><ShieldCheck size={16}/><span>ISOLATED AGENT WORK · Real local Git operations · Explicit approval required to merge.</span></div>
    {error && <div className="error-banner" role="alert">{error}</div>}
    {notice && <p className="workspace-notice" role="status">{notice}</p>}
    <div className="section-heading"><h2>Workspace isolation</h2><button className="primary" disabled={pending || loading || !config?.git.available} onClick={() => void act(async () => { const demo = await request<{ project_id: string }>('/workspace-demo', { method: 'POST' }); await refresh(); setProjectId(demo.project_id) })}>Run real Git demo</button></div>
    <p className="footnote">Two simulated agents exchange an API contract, write actual files and submit separate commits. Review each contribution, approve it, then merge. No remote pushes.</p>
    {loading ? <p role="status">Loading Git workspaces…</p> : <>
      {config && <details className="panel workspace-policy"><summary>Git availability and authorized directories</summary><p>{config.git.available ? config.git.version : config.git.error}</p><p>{config.integration_policy}</p><p>Additional repositories: restart with <code>.\start.ps1 -RepositoryRoot 'C:\path\to\projects'</code>.</p>{config.authorized_roots.map(root => <code key={root}>{root}</code>)}</details>}
      <label className="workspace-project">Workspace project<select aria-label="Workspace project" value={projectId} disabled={pending} onChange={e => setProjectId(e.target.value)}><option value="">Choose project</option>{projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      {!projects.length && <div className="panel empty"><GitBranch/><h3>No projects yet</h3><p>Create a project or run the real Git demo.</p></div>}
      {projectId && !repository && <form className="panel engine-form" aria-label="Authorize repository" onSubmit={e => { e.preventDefault(); void act(async () => { await request(`/projects/${projectId}/repository`, { method: 'POST', body: JSON.stringify({ path: repositoryPath, authorize: authorized, ...(baseBranch ? { base_branch: baseBranch } : {}) }) }); setNotice('Repository authorized. New project tasks receive isolated worktrees.') }) }}><h3>Select a local Git repository</h3><fieldset disabled={pending}><label>Absolute repository path<input required value={repositoryPath} onChange={e => setRepositoryPath(e.target.value)} placeholder="C:\projects\my-app"/></label><label>Base branch (optional)<input value={baseBranch} onChange={e => setBaseBranch(e.target.value)} placeholder="Current checked-out branch"/></label><label className="checkbox-label"><input type="checkbox" checked={authorized} onChange={e => setAuthorized(e.target.checked)}/>I authorize Codeflux to create task worktrees and branches in this repository.</label><p className="field-help">Only startup-authorized directories are accepted. Existing working files and the index remain untouched. Repositories must have an initial commit and a primary .git directory; links, submodules and custom Git filters are restricted.</p><button className="primary" disabled={!authorized || !config?.git.available}>Authorize repository</button></fieldset></form>}
      {repository && <>
        <div className="panel repository-summary"><GitBranch size={18}/><div><strong>{repository.base_branch} → {repository.integration_branch}</strong><code>{repository.path}</code><small>Integration tip: {repository.target_head || 'Unavailable'}</small>{repository.error && <p className="task-error">{repository.error}</p>}<details><summary>Local branches</summary>{repository.branches?.map(branch => <code key={branch}>{branch}</code>)}</details></div></div>
        <p className="footnote">Merges advance the dedicated integration branch. Your currently checked-out branch and uncommitted files stay intact. No automatic checkout, cleanup or original-branch merge.</p>
        <div className="engine-actions"><button className="secondary" disabled={pending} onClick={() => void act(inspectIntegration)}>Browse integrated files</button>{repository.is_demo ? <button className="secondary" disabled={pending} onClick={() => void act(async () => { const result = await request<{ checks: string[] }>(`/repositories/${repository.id}/verify-demo`, { method: 'POST' }); setNotice(`Combined demo passed: ${result.checks.join(' · ')}`) })}>Verify combined demo</button> : null}</div>
        {integrated && <div className="panel integrated-files"><h3>Integrated Git tree · {integrated.head.slice(0, 12)}</h3><div className="file-buttons">{integrated.files.map(item => <button className="text-button" disabled={pending} key={item.path} onClick={() => void act(async () => { setIntegratedFile(await request(`/repositories/${repository.id}/integrated-files?path=${encodeURIComponent(item.path)}`)) })}>{item.path}</button>)}</div>{integratedFile && <><h4>{integratedFile.path}</h4><pre>{integratedFile.binary ? 'Binary file' : integratedFile.content}</pre></>}</div>}
        {view === 'Files' ? <div className="workspace-layout">
          <aside className="panel workspace-list"><h3>Agent workspaces <span className="badge">{scopedWorkspaces.length}</span></h3>{!scopedWorkspaces.length && <p className="field-help">Create a task for this project in Tasks. Each assignment receives a separate worktree.</p>}{scopedWorkspaces.map(w => <button className={`workspace-option ${workspaceId === w.id ? 'selected' : ''}`} key={w.id} disabled={pending} onClick={() => { fileRequest.current++; setWorkspaceId(w.id); setFile(null); setState(null); setDiff('') }}><strong>{w.agent_name} · {w.provider && w.provider !== 'simulated' ? `REAL ${w.provider}` : 'Simulated'}</strong><span>{w.task_title}</span><small>{w.status} · {w.branch}</small>{w.error && <small className="task-error">{w.error}</small>}</button>)}</aside>
          <div className="panel workspace-editor">{!workspaceId ? <div className="empty"><FileCode/><h3>Select an agent workspace</h3></div> : !state ? <p role="status">Loading worktree…</p> : <>
            <h3>Isolated files</h3><code className="workspace-path">{state.path}</code><p className="footnote">Branch {state.branch} · HEAD {state.head.slice(0, 12)}</p>
            <div className="file-buttons">{[...new Set([...state.files.map(f => f.path), ...state.changes.map(f => f.path)])].sort().map(path => <button className={`text-button ${file?.path === path ? 'active-file' : ''}`} key={path} disabled={pending} onClick={() => void openFile(path)}>{path}<span className="badge">{state.changes.find(c => c.path === path)?.status || 'tracked'}</span></button>)}</div>
            <form className="engine-actions" onSubmit={e => { e.preventDefault(); if (newPath.trim()) void openFile(newPath.trim()) }}><input aria-label="New file path" placeholder="src/new-file.ts" value={newPath} onChange={e => setNewPath(e.target.value)} disabled={pending}/><button className="secondary" disabled={pending || !newPath.trim()}>Open / new file</button></form>
            {file && <><h4>{file.path} {!file.exists && <span className="badge">Not present</span>}</h4>{file.binary ? <p>Binary file · editing disabled</p> : <><textarea className="code-editor" aria-label="File contents" spellCheck={false} rows={12} value={content} disabled={pending || frozen} onChange={e => setContent(e.target.value)}/><div className="engine-actions"><button className="primary" disabled={pending || frozen} onClick={() => void act(() => saveFile())}>Save file</button><button className="secondary" disabled={pending || frozen || !file.exists} onClick={() => { if (window.confirm(`Delete ${file.path} from this isolated worktree?`)) void act(() => saveFile(true)) }}>Delete file</button><button className="text-button" disabled={pending} onClick={() => { if (content === file.content || window.confirm('Discard unsaved editor text and reload this file?')) void openFile(file.path) }}>Reload file</button></div></>}
              <h4>Working diff against assigned branch HEAD</h4><pre className="git-diff">{diff || 'No uncommitted content changes.'}</pre></>}
            <div className="workspace-commit"><h4>Commit and submit</h4><p className="field-help">{state.changes.length} uncommitted file changes. Commits stay on this agent branch; submission requests review.</p><input aria-label="Commit message" placeholder="Describe this contribution" value={commitMessage} disabled={pending || frozen} onChange={e => setCommitMessage(e.target.value)}/><div className="engine-actions"><button className="secondary" disabled={pending || frozen || !commitMessage.trim() || !state.changes.length} onClick={() => void act(async () => { await request(`/workspaces/${workspaceId}/commit`, { method: 'POST', body: JSON.stringify({ message: commitMessage }) }); setCommitMessage(''); setNotice('Committed on the assigned agent branch.') })}>Commit changes</button><button className="primary" disabled={pending || frozen || !!state.changes.length} onClick={() => void act(async () => { await request(`/workspaces/${workspaceId}/submit`, { method: 'POST', body: JSON.stringify({ head: state.head }) }); setNotice('Submitted for review. Approve and merge from Git changes.') })}>Submit for review</button></div>{frozen && <p className="field-help">Submitted work is frozen. Reject a pending contribution before editing. Merged work is retained read-only.</p>}</div>
          </>}</div>
        </div> : <div className="workspace-layout">
          <aside className="panel workspace-list"><h3>Contributions & approvals</h3>{!scopedContributions.length && <p className="field-help">No contributions submitted. Commit and submit from Files, or run the Git demo.</p>}{scopedContributions.map(item => <button className={`workspace-option ${reviewId === item.id ? 'selected' : ''}`} key={item.id} disabled={pending} onClick={() => { setReview(null); setReviewId(item.id); setNote('') }}><strong>{item.agent_name} · {item.provider && item.provider !== 'simulated' ? `REAL ${item.provider}` : 'Simulated'}</strong><span>{item.task_title}</span><small>{item.status} · {new Date(item.created_at).toLocaleString()}</small>{item.error && <small className="task-error">{item.error}</small>}</button>)}</aside>
          <div className="panel contribution-review">{!review ? <div className="empty"><ShieldCheck/><h3>{reviewId ? 'Loading contribution…' : 'Select a contribution to review'}</h3></div> : <>
            <h3>Review committed contribution <span className="badge">{review.status}</span></h3><p className="footnote">Source {review.source_head} → {review.integration_branch}</p><p className="footnote">Current target {review.current_target_head}</p>{review.current_source_head !== review.source_head && <p className="task-error">Source branch changed. Reject and resubmit before approval.</p>}{review.error && <p className="task-error">{review.error}</p>}
            {review.changes.map(change => <div key={change.path}><h4>{change.path} <span className="badge">{change.status}</span></h4><pre className="git-diff">{change.diff || 'No textual diff'}</pre></div>)}
            {['pending', 'approved', 'stale', 'conflict'].includes(review.status) && <><label>Review note<textarea aria-label="Review note" rows={2} value={note} disabled={pending} onChange={e => setNote(e.target.value)}/></label><div className="engine-actions"><button className="primary" disabled={pending || review.current_source_head !== review.source_head} onClick={() => void act(async () => { await request(`/contributions/${review.id}/approve`, { method: 'POST', body: JSON.stringify({ source_head: review.source_head, target_head: review.current_target_head, note }) }); setNotice('Approved this source and target snapshot. Click Merge approved changes to integrate.') })}>Approve snapshot</button><button className="secondary" disabled={pending} onClick={() => void act(async () => { await request(`/contributions/${review.id}/reject`, { method: 'POST', body: JSON.stringify({ source_head: review.source_head, target_head: review.current_target_head, note }) }); setNotice('Rejected. Files, branch and commit remain available.') })}>Reject contribution</button>{review.status === 'approved' && <button className="primary" disabled={pending} onClick={() => void act(async () => { const result = await request<Contribution>(`/contributions/${review.id}/merge`, { method: 'POST' }); setNotice(`Merged ${result.merge_commit} into the dedicated integration branch.`); setIntegrated(null) })}><GitMerge size={14}/>Merge approved changes</button>}</div></>}
            {review.review_note && <p>Saved review: {review.review_note}</p>}{review.merge_commit && <p className="result-summary">Integration commit: {review.merge_commit}</p>}
          </>}</div>
        </div>}
      </>}
    </>}
  </section>
}
