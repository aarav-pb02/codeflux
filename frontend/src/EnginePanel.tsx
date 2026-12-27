import { useState, type FormEvent } from 'react'
import { Bot, Play, Plus, RotateCcw, Square, Zap } from 'lucide-react'
import { api, type Agent, type Project, type Task } from './api'

type Props = { view: 'Agents' | 'Tasks'; agents: Agent[]; tasks: Task[]; projects: Project[]; refresh: () => Promise<void> }
export default function EnginePanel({ view, agents, tasks, projects, refresh }: Props) {
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const [editing, setEditing] = useState<Agent | 'new' | null>(null)
  const [showTask, setShowTask] = useState(false)
  const [details, setDetails] = useState<Record<string, Task>>({})
  async function act(work: () => Promise<unknown>) {
    setPending(true); setError('')
    try { await work(); await refresh() }
    catch (e) { setError((e as Error).message) }
    finally { setPending(false) }
  }
  async function inspect(task: Task) {
    await act(async () => { const detail = await api<Task>(`/tasks/${task.id}`); setDetails(previous => ({ ...previous, [task.id]: detail })) })
  }
  return <section className="engine-panel">
    <div className="simulation-notice"><Bot size={16}/><span>SIMULATED EXECUTION · Local asyncio workers. No AI provider or project files are used.</span></div>
    {error && <div className="error-banner" role="alert">{error}</div>}
    <div className="section-heading"><h2>{view === 'Agents' ? 'Agent management' : 'Task execution'} <span>{view === 'Agents' ? agents.length : tasks.length}</span></h2><div className="engine-actions">{view === 'Agents' ? <button className="secondary" onClick={() => setEditing('new')} disabled={pending}><Plus size={14}/>Register agent</button> : <><button className="secondary" onClick={() => setShowTask(!showTask)} disabled={pending}><Plus size={14}/>{showTask ? 'Close task form' : 'New task'}</button><button className="primary" disabled={pending || tasks.some(t => t.title.startsWith('Demo · ') && ['queued', 'running'].includes(t.status))} onClick={() => void act(() => api('/demo', { method: 'POST' }))}><Zap size={14}/>Run simulated demo</button></>}</div></div>
    {view === 'Agents' ? <>
      {editing && <AgentEditor key={editing === 'new' ? 'new' : editing.id} agent={editing === 'new' ? undefined : editing} pending={pending} cancel={() => setEditing(null)} save={value => act(async () => { await api(editing === 'new' ? '/agents' : `/agents/${editing.id}`, { method: editing === 'new' ? 'POST' : 'PATCH', body: JSON.stringify(value) }); setEditing(null) })}/>}
      <div className="agent-grid">{agents.map(agent => <article className="agent-card" key={agent.id}><div className="section-heading"><span className="agent-avatar"><Bot size={20}/></span><span className={`status-badge ${agent.status}`}>{agent.status}</span></div><h3>{agent.name} <span className="badge">{agent.provider === 'simulated' ? 'Simulated' : 'Unavailable'}</span></h3><p>{agent.capabilities.join(' · ')}</p><p className="footnote">{agent.provider === 'simulated' ? 'Local simulation' : `${agent.provider}: not integrated`}</p><code className="agent-id">{agent.id}</code><div className="engine-actions"><button className="secondary" disabled={pending || agent.status === 'working'} onClick={() => setEditing(agent)}>Configure {agent.name}</button><button className="secondary" disabled={pending || agent.status === 'working'} onClick={() => void act(() => api(`/agents/${agent.id}`, { method: 'PATCH', body: JSON.stringify({ enabled: !agent.enabled }) }))}>{agent.enabled ? 'Disable' : 'Enable'} {agent.name}</button></div>{agent.status === 'working' && <p className="field-help">Cancel or finish its task before configuring this agent.</p>}</article>)}</div>
    </> : <>
      <p className="footnote">Up to four tasks run concurrently, one per agent. Retries are manual and bounded. Latest 200 tasks shown; full history remains in SQLite.</p>
      {showTask && <TaskEditor agents={agents} projects={projects} pending={pending} save={value => act(async () => { await api('/tasks', { method: 'POST', body: JSON.stringify(value) }); setShowTask(false) })}/>}
      {!tasks.length ? <div className="panel empty"><Play size={26}/><h3>No simulated tasks yet</h3><p>Create a task or run the four-agent demo to see concurrent execution.</p></div> : <div className="task-list">{tasks.map(task => {
        const agent = agents.find(a => a.id === (task.agent_id || task.requested_agent_id))
        return <article className="panel task-card" key={task.id}><div className="task-heading"><div><h3>{task.title}</h3><p>{task.capability} · {agent?.name || 'Automatic assignment'} · Attempt {task.attempts}/{task.max_attempts} · Simulated</p></div><span className={`status-badge ${task.status}`}>{task.status}</span></div><progress aria-label={`Progress for ${task.title}`} max={100} value={task.progress}/><div className="task-message"><span>{task.message}</span><span>{task.progress}%</span></div>{task.error && <p className="task-error">{task.error}</p>}{task.result && <p className="result-summary">{String(task.result.summary)}</p>}
          <div className="engine-actions">{task.status === 'queued' && <><label className="assignment-label">Assign<select aria-label={`Assign ${task.title}`} disabled={pending} value={task.requested_agent_id || ''} onChange={e => void act(() => api(`/tasks/${task.id}/assignment`, { method: 'PATCH', body: JSON.stringify({ agent_id: e.target.value || null }) }))}><option value="">Automatic</option>{agents.filter(a => a.capabilities.includes(task.capability)).map(a => <option key={a.id} value={a.id}>{a.name} · {a.status}</option>)}</select></label><button className="secondary" disabled={pending} onClick={() => void act(() => api(`/tasks/${task.id}/start`, { method: 'POST' }))}><Play size={13}/>Execute</button></>}{['queued', 'running'].includes(task.status) && <button className="secondary" disabled={pending} onClick={() => void act(() => api(`/tasks/${task.id}/cancel`, { method: 'POST' }))}><Square size={13}/>Cancel task</button>}{['failed', 'cancelled', 'interrupted'].includes(task.status) && <button className="secondary" disabled={pending || task.attempts >= task.max_attempts} onClick={() => void act(() => api(`/tasks/${task.id}/retry`, { method: 'POST' }))}><RotateCcw size={13}/>{task.attempts >= task.max_attempts ? 'Attempt limit reached' : 'Retry task'}</button>}<button className="text-button" disabled={pending} onClick={() => void inspect(task)}>Inspect result & history</button></div>
          {details[task.id] && <div className="task-details"><h4>Saved context</h4><p>{task.prompt || 'No prompt supplied'}</p><p>Created {new Date(task.created_at).toLocaleString()} · Project: {projects.find(p => p.id === task.project_id)?.name || 'Standalone / removed project'}</p><h4>Latest structured result</h4><pre>{JSON.stringify(task.result, null, 2)}</pre><h4>Attempt history</h4>{details[task.id].history?.length ? details[task.id].history!.map(attempt => <div key={attempt.attempt}><p>#{attempt.attempt} · {agents.find(a => a.id === attempt.agent_id)?.name || attempt.agent_id} · {attempt.status}</p>{attempt.error && <p className="task-error">{attempt.error}</p>}{attempt.result && <pre>{JSON.stringify(attempt.result, null, 2)}</pre>}</div>) : <p>No execution attempts yet.</p>}<button className="text-button" onClick={() => setDetails(previous => { const next = { ...previous }; delete next[task.id]; return next })}>Close details</button></div>}
        </article>
      })}</div>}
    </>}
  </section>
}

type AgentConfig = Pick<Agent, 'name' | 'provider' | 'capabilities' | 'enabled'>
function AgentEditor({ agent, pending, save, cancel }: { agent?: Agent; pending: boolean; save: (value: AgentConfig) => Promise<void>; cancel: () => void }) {
  const [name, setName] = useState(agent?.name || '')
  const [capabilities, setCapabilities] = useState(agent?.capabilities.join(', ') || 'frontend')
  const [provider, setProvider] = useState(agent?.provider || 'simulated')
  const [enabled, setEnabled] = useState(agent?.enabled ?? true)
  return <form className="panel engine-form" aria-label="Agent configuration" onSubmit={e => { e.preventDefault(); void save({ name, capabilities: capabilities.split(',').map(c => c.trim()).filter(Boolean), provider, enabled }) }}><h3>{agent ? `Configure ${agent.name}` : 'Register simulated agent'}</h3><fieldset disabled={pending}><div className="form-grid"><label>Agent name<input required maxLength={100} value={name} onChange={e => setName(e.target.value)}/></label><label>Provider<select value={provider} onChange={e => setProvider(e.target.value)}><option value="simulated">Simulated · available</option>{['codex', 'claude', 'antigravity', 'freebuff'].map(p => <option key={p} value={p}>{p} · unavailable</option>)}</select></label><label>Capabilities (comma separated)<input required value={capabilities} onChange={e => setCapabilities(e.target.value)} placeholder="frontend, testing"/></label><label className="checkbox-label"><input type="checkbox" checked={enabled} onChange={e => setEnabled(e.target.checked)}/>Enabled</label></div><p className="field-help">Use lowercase capability tags. Unavailable providers leave agents blocked.</p><div className="engine-actions"><button type="submit" className="primary">Save agent</button><button type="button" className="secondary" onClick={cancel}>Cancel configuration</button></div></fieldset></form>
}

function TaskEditor({ agents, projects, pending, save }: { agents: Agent[]; projects: Project[]; pending: boolean; save: (value: Record<string, unknown>) => Promise<void> }) {
  const [title, setTitle] = useState('')
  const [prompt, setPrompt] = useState('')
  const [capability, setCapability] = useState('frontend')
  const [agentId, setAgentId] = useState('')
  const [projectId, setProjectId] = useState('')
  const [duration, setDuration] = useState(6)
  const [failure, setFailure] = useState('none')
  const [maxAttempts, setMaxAttempts] = useState(3)
  const capabilities = [...new Set(['frontend', 'backend', 'database', 'testing', ...agents.flatMap(a => a.capabilities)])]
  function submit(e: FormEvent) { e.preventDefault(); void save({ title, prompt, capability, agent_id: agentId || null, project_id: projectId || null, duration_seconds: duration, failure_mode: failure, max_attempts: maxAttempts }) }
  return <form className="panel engine-form" aria-label="New simulated task" onSubmit={submit}><h3>New simulated task</h3><fieldset disabled={pending}><label>Task title<input required maxLength={200} value={title} onChange={e => setTitle(e.target.value)}/></label><label>Task prompt<textarea rows={3} maxLength={20000} value={prompt} onChange={e => setPrompt(e.target.value)}/></label><div className="form-grid"><label>Required capability<select value={capability} onChange={e => { setCapability(e.target.value); setAgentId('') }}>{capabilities.map(c => <option key={c}>{c}</option>)}</select></label><label>Assigned agent<select value={agentId} onChange={e => setAgentId(e.target.value)}><option value="">Automatic · match capability</option>{agents.filter(a => a.capabilities.includes(capability)).map(a => <option key={a.id} value={a.id}>{a.name} · {a.status}</option>)}</select></label><label>Project<select value={projectId} onChange={e => setProjectId(e.target.value)}><option value="">Standalone task</option>{projects.map(p => <option value={p.id} key={p.id}>{p.name}</option>)}</select></label><label>Simulation duration (seconds)<input type="number" min={0.2} max={60} step={0.2} required value={duration} onChange={e => setDuration(Number(e.target.value))}/></label><label>Controlled failure<select value={failure} onChange={e => setFailure(e.target.value)}><option value="none">No failure</option><option value="once">Fail first attempt, then succeed</option><option value="always">Fail every attempt</option></select></label><label>Maximum attempts<input type="number" min={1} max={5} required value={maxAttempts} onChange={e => setMaxAttempts(Number(e.target.value))}/></label></div><p className="field-help">Creating queues the task for automatic execution. Disabled, busy or incompatible agents leave it queued until a match is available.</p><button type="submit" className="primary" disabled={!title.trim()}>Create & queue task</button></fieldset></form>
}
