import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { Activity as ActivityIcon, ArrowDownLeft, ArrowUpRight, Bot, Check, ChevronRight, Circle, Command, Folder, GitBranch, Layers, LayoutDashboard, ListTodo, LoaderCircle, MessageSquare, Plus, Search, Settings, Terminal, Trash2, X, Zap } from 'lucide-react'
import { api, type Activity, type Agent, type Project, type ProjectInput, type Task } from './api'
import EnginePanel from './EnginePanel'
import CommunicationPanel from './CommunicationPanel'
import codefluxMark from './assets/codeflux-mark.svg'

const navigation = [
  { name: 'Overview', icon: LayoutDashboard }, { name: 'Projects', icon: Folder },
  { name: 'Agents', icon: Bot }, { name: 'Tasks', icon: ListTodo },
  { name: 'Communication', icon: MessageSquare }, { name: 'Files', icon: Layers },
  { name: 'Git changes', icon: GitBranch }, { name: 'Logs', icon: Terminal }, { name: 'Settings', icon: Settings },
]
const future: Record<string, { phase: number; text: string }> = {
  Files: { phase: 4, text: 'Project file access will be introduced with workspace isolation and approval controls.' },
  'Git changes': { phase: 4, text: 'Worktree isolation, file diffs and contribution approvals will arrive with workspace safety.' },
}
const emptyProject: ProjectInput = { name: '', description: '', prompt: '', status: 'draft' }
const shortDate = (date: string) => new Date(date).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })

export default function App() {
  const [page, setPage] = useState('Overview')
  const [projects, setProjects] = useState<Project[]>([])
  const [activity, setActivity] = useState<Activity[]>([])
  const [agents, setAgents] = useState<Agent[]>([])
  const [tasks, setTasks] = useState<Task[]>([])
  const [revision, setRevision] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [health, setHealth] = useState(false)
  const [live, setLive] = useState(false)
  const [search, setSearch] = useState('')
  const [modal, setModal] = useState<{ project?: Project } | null>(null)
  const [form, setForm] = useState<ProjectInput>(emptyProject)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')
  const opener = useRef<HTMLElement | null>(null)
  const dialog = useRef<HTMLDivElement>(null)
  const loadRequest = useRef(0)
  const load = useCallback(async () => {
    const request = ++loadRequest.current
    try {
      const [p, a, g, t] = await Promise.all([api<Project[]>('/projects'), api<Activity[]>('/activity'), api<Agent[]>('/agents'), api<Task[]>('/tasks')])
      if (request !== loadRequest.current) return
      setProjects(p); setActivity(a); setAgents(g); setTasks(t); setError(''); setRevision(v => v + 1)
    } catch (e) { if (request === loadRequest.current) setError((e as Error).message) }
    finally { if (request === loadRequest.current) setLoading(false) }
  }, [])

  useEffect(() => {
    let disposed = false
    let socket: WebSocket | undefined
    let retry: ReturnType<typeof setTimeout>
    void load()
    const check = () => { void api<{ status: string }>('/health').then(r => { if (!disposed) setHealth(r.status === 'ok') }).catch(() => { if (!disposed) setHealth(false) }) }
    check()
    const timer = setInterval(check, 30000)
    const connect = () => {
      socket = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/activity`)
      socket.onopen = () => { if (!disposed) { setLive(true); void load(); check() } }
      socket.onmessage = event => { try { const data = JSON.parse(event.data); if (data.type !== 'connected') void load() } catch { setError('Received an invalid activity update') } }
      socket.onclose = () => { if (!disposed) { setLive(false); retry = setTimeout(connect, 3000) } }
      socket.onerror = () => socket?.close()
    }
    connect()
    return () => { disposed = true; clearInterval(timer); clearTimeout(retry); socket?.close() }
  }, [load])

  const close = useCallback(() => { setModal(null); opener.current?.focus() }, [])
  useEffect(() => {
    if (!modal) return
    dialog.current?.querySelector<HTMLInputElement>('input')?.focus()
    const keydown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !saving) close()
      if (e.key === 'Tab') {
        const items = dialog.current?.querySelectorAll<HTMLElement>('button:not(:disabled), input, textarea, select')
        if (!items?.length) return
        const first = items[0], last = items[items.length - 1]
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
      }
    }
    document.addEventListener('keydown', keydown)
    return () => document.removeEventListener('keydown', keydown)
  }, [modal, saving, close])

  function open(project?: Project) {
    opener.current = document.activeElement as HTMLElement
    setForm(project ? { name: project.name, description: project.description, prompt: project.prompt, status: project.status } : { ...emptyProject })
    setFormError(''); setModal({ project })
  }
  async function save(e: FormEvent) {
    e.preventDefault(); setSaving(true); setFormError('')
    try {
      await api(modal?.project ? `/projects/${modal.project.id}` : '/projects', { method: modal?.project ? 'PATCH' : 'POST', body: JSON.stringify(form) })
      close(); await load()
    } catch (e) { setFormError((e as Error).message) }
    finally { setSaving(false) }
  }
  async function remove(project: Project) {
    if (!window.confirm(`Delete “${project.name}”? This permanently removes its project record. Activity history is retained.`)) return
    setSaving(true)
    try { await api(`/projects/${project.id}`, { method: 'DELETE' }); close(); await load() }
    catch (e) { setFormError((e as Error).message) }
    finally { setSaving(false) }
  }
  const filtered = projects.filter(p => `${p.name} ${p.description}`.toLowerCase().includes(search.toLowerCase()))
  const active = projects.filter(p => p.status === 'active').length

  const agentCards = <div className="agent-grid">{agents.map((agent, i) => <article className="agent-card" key={agent.id}>
    <div className="flex items-center justify-between"><span className={`agent-avatar avatar-${i}`}><Bot size={22}/></span><span className="badge">{agent.provider === 'simulated' ? 'Simulated' : 'Unavailable'}</span></div>
    <h3>{agent.name}<span className="muted"> / {agent.capabilities.join(' · ')}</span></h3><p>{agent.provider === 'simulated' ? 'Local simulation provider' : 'Provider not integrated'}</p>
    <div className="agent-footer"><span><Circle size={7} fill="currentColor"/> {agent.status}</span><span>{agent.provider === 'simulated' ? 'SIM' : 'N/A'}</span></div>
  </article>)}</div>
  const activityList = <div className="activity-list">{!activity.length ? <div className="empty"><ActivityIcon size={26}/><h3>No activity yet</h3><p>Project changes will appear here in real time.</p></div> : activity.slice(0, page === 'Logs' ? 100 : 6).map(event => <div className="activity-row" key={event.id}><span className="event-icon">{event.type === 'project.created' ? <Plus size={14}/> : event.type === 'project.deleted' ? <Trash2 size={14}/> : <Check size={14}/>}</span><div><p>{event.message}</p><small>{event.type.startsWith('project.') ? 'Project management' : 'Simulated engine'} <span>·</span> {shortDate(event.created_at)}</small></div><span className="event-type">{event.type.split('.')[1]}</span></div>)}</div>

  return <div className="app-shell">
    <aside className="sidebar"><a href="#" className="brand" onClick={e => { e.preventDefault(); setPage('Overview') }}><span className="brand-mark"><img src={codefluxMark} alt=""/></span>codeflux<span className="version">α</span></a>
      <div className="workspace-label"><span className="workspace-icon">C</span><div>Local workspace<small>Personal environment</small></div><span className="local-pill">LOCAL</span></div>
      <p className="nav-caption">WORKSPACE</p><nav>{navigation.map(item => <button key={item.name} className={`nav-item ${page === item.name ? 'selected' : ''}`} onClick={() => setPage(item.name)} aria-current={page === item.name ? 'page' : undefined}><item.icon size={17}/>{item.name}{item.name === 'Projects' && <span className="nav-count">{projects.length}</span>}{item.name === 'Agents' && <span className="nav-count">{agents.length}</span>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="phase-note"><Zap size={16}/><strong>Collaboration</strong><span>Phase 03</span><div className="phase-track"><span/></div><p>Project-scoped agent communication.</p></div><div className="local-status"><span className={`dot ${health ? 'green' : 'red'}`}/>{health ? 'Local backend healthy' : 'Backend unavailable'}<Terminal size={14}/></div></div>
    </aside>
    <div className="main-shell"><header className="topbar"><div className="breadcrumb">Workspace <ChevronRight size={13}/><span>{page}</span></div><div className="topbar-right"><span className={`dot ${live ? 'green' : 'amber'}`}/><span>{live ? 'Live updates' : 'Reconnecting…'}</span><span className="topbar-divider"/><span className="profile">You</span></div></header>
      <main><div className="page-heading"><div><div className="eyebrow">YOUR LOCAL COMMAND CENTER</div><h1>{page === 'Overview' ? 'Workspace overview' : page}</h1><p>{page === 'Overview' ? 'Many minds. One mission. A clear view of what’s next.' : page === 'Projects' ? 'Shape the mission. Keep every project in view.' : page === 'Agents' ? 'Configure your local team. Real providers remain unavailable.' : page === 'Tasks' ? 'Create, assign and monitor simulated work.' : page === 'Communication' ? 'Project-scoped messages, shared context and coordinated tasks.' : page === 'Logs' ? 'A persistent record of workspace activity.' : page === 'Settings' ? 'Local environment and provider availability.' : 'Built one phase at a time.'}</p></div>{['Overview', 'Projects'].includes(page) && <button className="primary" onClick={() => open()}><Plus size={16}/>New project</button>}</div>
        {error && <div className="error-banner" role="alert"><span>{error}</span><button onClick={() => void load()}>Retry</button></div>}
        {!live && !loading && <div className="connection-note">Live updates disconnected. Reconnecting automatically.<button onClick={() => void load()}>Refresh data</button></div>}
        {loading ? <div className="loading" role="status"><LoaderCircle className="spin" size={22}/>Loading workspace…</div> : <>
        {page === 'Overview' && <><div className="stats-grid">{[{ label: 'Total projects', value: projects.length, icon: Folder, note: 'In your workspace' }, { label: 'Active projects', value: active, icon: Zap, note: 'Manually marked active' }, { label: 'Registered agents', value: agents.length, icon: Bot, note: 'Local simulation engine' }, { label: 'Activity events', value: activity.length, icon: ActivityIcon, note: 'Latest 100 retained in view' }].map(s => <article className="stat-card" key={s.label}><div>{s.label}<s.icon size={17}/></div><strong>{s.value.toString().padStart(2, '0')}</strong><p>{s.note}</p></article>)}</div>
          <div className="mission-banner"><span className="mission-symbol"><Command size={24}/></span><div><span className="badge accent">PHASE 03 · COLLABORATION</span><h2>One project. A connected simulated team.</h2><p>Exchange contracts, hand off results, and coordinate dependent tasks.</p></div><button className="secondary" onClick={() => setPage('Communication')}>Open collaboration<ArrowUpRight size={16}/></button></div></>}
        {['Overview', 'Projects'].includes(page) && <section><div className="section-heading"><h2>Projects <span>{projects.length}</span></h2>{page === 'Overview' ? <button className="text-button" onClick={() => setPage('Projects')}>View all projects<ArrowUpRight size={14}/></button> : <label className="search"><Search size={15}/><input aria-label="Search projects" placeholder="Search projects…" value={search} onChange={e => setSearch(e.target.value)}/></label>}</div>
          <div className="project-panel">{!filtered.length ? <div className="empty"><span className="empty-icon"><Folder size={26}/></span><h3>{search ? 'No matching projects' : 'Your next idea belongs here'}</h3><p>{search ? 'Try a different name or description.' : 'Create your first project to give the workspace a mission.'}</p>{!search && <button className="secondary" onClick={() => open()}><Plus size={15}/>Create project</button>}</div> : <><div className="project-table-header"><span>PROJECT</span><span>STATUS</span><span>UPDATED</span><span/></div>{(page === 'Overview' ? filtered.slice(0, 4) : filtered).map(project => <button className="project-row" key={project.id} onClick={() => open(project)} aria-label={`Manage ${project.name}`}><span className="project-title"><span className="project-icon"><Folder size={18}/></span><span><strong>{project.name}</strong><small>{project.description || 'No description yet'}</small></span></span><span><span className={`status-badge ${project.status}`}><span className="dot"/>{project.status}</span></span><time>{shortDate(project.updated_at)}</time><ChevronRight size={15}/></button>)}</>}</div>
        </section>}
        {page === 'Overview' && <section><div className="section-heading"><h2>Agent team <span>SIMULATION</span></h2><button className="text-button" onClick={() => setPage('Agents')}>Manage agents<ArrowUpRight size={14}/></button></div>{agentCards}</section>}
        {(page === 'Agents' || page === 'Tasks') && <EnginePanel view={page} agents={agents} tasks={tasks} projects={projects} refresh={load}/>}
        {page === 'Communication' && <CommunicationPanel projects={projects} agents={agents} tasks={tasks} revision={revision} refresh={load}/>}
        {['Overview', 'Logs'].includes(page) && <section><div className="section-heading"><h2>Recent activity</h2><span className="section-note"><span className={`dot ${live ? 'green' : 'amber'}`}/>{live ? 'Live' : 'Offline'}</span></div><div className="panel">{activityList}</div></section>}
        {future[page] && <div className="panel empty future-panel"><Layers size={32}/><span className="badge">Phase {future[page].phase}</span><h2>{page} is not available yet</h2><p>{future[page].text}</p><button className="secondary" onClick={() => setPage('Overview')}><ArrowDownLeft size={15}/>Back to overview</button></div>}
        {page === 'Settings' && <><section className="panel settings-panel"><h2>Environment</h2><div><span>Application</span><strong>Codeflux 0.3.0 · Phase 3</strong></div><div><span>Backend / SQLite</span><strong>{health ? 'Healthy' : 'Unavailable — check backend terminal'}</strong></div><div><span>Activity connection</span><strong>{live ? 'Connected' : 'Reconnecting'}</strong></div><div><span>Storage</span><strong>Local · data/conflux.db</strong></div><div><span>Network</span><strong>Localhost only</strong></div></section><section className="panel settings-panel"><h2>Providers</h2><p>Real integrations begin in Phase 5. No authentication is collected.</p>{['Codex CLI', 'Claude Code', 'Antigravity', 'Freebuff'].map(name => <div key={name}><span>{name}</span><span className="badge">Unavailable · not integrated</span></div>)}</section></>}
        </>}
        <footer><span><Command size={13}/> CODEFLUX</span><span>Local by design. Ready for what’s next.</span><span>PHASE 03 / 07</span></footer>
      </main>
    </div>
    {modal && <div className="modal-backdrop"><div className="modal" ref={dialog} role="dialog" aria-modal="true" aria-labelledby="dialog-title"><div className="modal-heading"><div><span className="eyebrow">PROJECT WORKSPACE</span><h2 id="dialog-title">{modal.project ? 'Manage project' : 'New project'}</h2></div><button className="icon-button" aria-label="Close dialog" onClick={close} disabled={saving}><X size={20}/></button></div><form onSubmit={save}><fieldset disabled={saving}><label>Name<input required maxLength={100} value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="e.g. Developer toolkit"/></label><label>Description<textarea maxLength={1000} rows={2} value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} placeholder="What are you building?"/></label><label>Project prompt<textarea maxLength={20000} rows={5} value={form.prompt} onChange={e => setForm({ ...form, prompt: e.target.value })} placeholder="Describe the mission, requirements, and constraints…"/></label><p className="field-help">Your prompt is saved as project context. Create simulated work in Tasks.</p><label>Status<select value={form.status} onChange={e => setForm({ ...form, status: e.target.value as ProjectInput['status'] })}><option value="draft">Draft</option><option value="active">Active</option><option value="paused">Paused</option><option value="completed">Completed</option></select></label></fieldset>{formError && <div className="error-banner" role="alert">{formError}</div>}<div className="modal-actions">{modal.project && <button type="button" className="danger" disabled={saving} onClick={() => void remove(modal.project!)}><Trash2 size={15}/>Delete</button>}<button type="button" className="secondary ml-auto" onClick={close} disabled={saving}>Cancel</button><button type="submit" className="primary" disabled={saving || !form.name.trim()}>{saving && <LoaderCircle size={15} className="spin"/>}{saving ? 'Saving…' : modal.project ? 'Save changes' : 'Create project'}</button></div></form></div></div>}
  </div>
}
