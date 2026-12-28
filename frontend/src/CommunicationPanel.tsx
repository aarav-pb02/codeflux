import { useEffect, useRef, useState, type FormEvent } from 'react'
import { MessageSquare, Plus, Send, Zap } from 'lucide-react'
import { api, type Agent, type Message, type Project, type SharedContext, type Task, type WaitingAgent } from './api'
import './communication.css'

type Props = { projects: Project[]; agents: Agent[]; tasks: Task[]; revision: number; refresh: () => Promise<void> }
const messageTypes = ['direct', 'broadcast', 'question', 'reply', 'progress', 'handoff'] as const
export default function CommunicationPanel({ projects, agents, tasks, revision, refresh }: Props) {
  const [projectId, setProjectId] = useState(projects[0]?.id || '')
  const [agentFilter, setAgentFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [messages, setMessages] = useState<Message[]>([])
  const [members, setMembers] = useState<string[]>([])
  const [waiting, setWaiting] = useState<WaitingAgent[]>([])
  const [context, setContext] = useState<SharedContext | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [loadError, setLoadError] = useState('')
  const [pending, setPending] = useState(false)
  const [localRevision, setLocalRevision] = useState(0)
  const [content, setContent] = useState('')
  const [recipient, setRecipient] = useState('')
  const [kind, setKind] = useState<Message['type']>('direct')
  const [correlation, setCorrelation] = useState<string | null>(null)
  const [newMember, setNewMember] = useState('')
  const draftKey = useRef<string | null>(null)
  const nextProject = useRef('')
  useEffect(() => { draftKey.current = null }, [content, recipient, kind, correlation, projectId])
  useEffect(() => {
    if (!projectId) return
    let active = true
    setLoading(true)
    const query = new URLSearchParams({ project_id: projectId })
    if (agentFilter) query.set('agent_id', agentFilter)
    if (typeFilter) query.set('type', typeFilter)
    const scope = agentFilter && agentFilter !== 'user' ? `?agent_id=${encodeURIComponent(agentFilter)}` : ''
    Promise.all([api<Message[]>(`/messages?${query}`), api<string[]>(`/projects/${projectId}/agents`), api<WaitingAgent[]>(`/communication/waiting?project_id=${projectId}`), api<SharedContext>(`/projects/${projectId}/context${scope}`)])
      .then(([m, a, w, c]) => { if (active) { setMessages(m); setMembers(a); setWaiting(w); setContext(c); setLoadError('') } })
      .catch(e => { if (active) setLoadError(e.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [projectId, agentFilter, typeFilter, revision, localRevision])
  useEffect(() => {
    if (nextProject.current && projects.some(p => p.id === nextProject.current)) { changeProject(nextProject.current); nextProject.current = ''; return }
    if (projectId && !projects.some(p => p.id === projectId)) { setProjectId(''); setMessages([]); setMembers([]); setContext(null); setWaiting([]) }
  }, [projects, projectId])
  async function act(work: () => Promise<void>) {
    setPending(true); setError('')
    try { await work(); await refresh(); setLocalRevision(v => v + 1) }
    catch (e) { setError((e as Error).message) }
    finally { setPending(false) }
  }
  function changeProject(value: string) {
    setProjectId(value); setAgentFilter(''); setCorrelation(null); setRecipient(''); setKind('direct'); setContent(''); setMessages([]); setContext(null); setWaiting([]); setMembers([])
  }
  async function send(e: FormEvent) {
    e.preventDefault()
    await act(async () => {
      draftKey.current ??= crypto.randomUUID()
      await api(`/projects/${projectId}/messages`, { method: 'POST', body: JSON.stringify({ recipient: kind === 'broadcast' ? null : recipient, type: kind, content, correlation_id: correlation, idempotency_key: draftKey.current }) })
      setContent(''); setCorrelation(null); setKind('direct'); draftKey.current = null
    })
  }
  const label = (id: string | null) => id === 'user' ? 'You' : id === null ? 'Project broadcast' : agents.find(a => a.id === id)?.name || id
  const threads = new Map<string, Message[]>()
  for (const message of [...messages].reverse()) threads.set(message.correlation_id, [...(threads.get(message.correlation_id) || []), message])
  const projectTasks = tasks.filter(task => task.project_id === projectId)
  return <section className="communication-panel">
    <div className="simulation-notice"><MessageSquare size={17}/><span>PROJECT COLLABORATION · Messages are persisted and consumed by project agents; each participant lists its provider.</span></div>
    <div className="section-heading"><h2>Project communication</h2><button className="primary" disabled={pending} onClick={() => void act(async () => { const demo = await api<{ project_id: string }>('/collaboration-demo', { method: 'POST' }); nextProject.current = demo.project_id })}><Zap size={14}/>Run calculator collaboration</button></div>
    {(error || loadError) && <div className="error-banner" role="alert"><span>{error || loadError}</span><button onClick={() => { setError(''); setLocalRevision(v => v + 1) }}>Reload communication</button></div>}
    <div className="panel communication-filters"><label>Project<select aria-label="Communication project" value={projectId} onChange={e => changeProject(e.target.value)}><option value="">Choose a project</option>{projects.map(p => <option value={p.id} key={p.id}>{p.name}</option>)}</select></label><label>Agent<select aria-label="Filter messages by agent" disabled={!projectId} value={agentFilter} onChange={e => setAgentFilter(e.target.value)}><option value="">All project participants</option><option value="user">You</option>{members.map(id => <option key={id} value={id}>{label(id)}</option>)}</select></label><label>Type<select aria-label="Filter messages by type" disabled={!projectId} value={typeFilter} onChange={e => setTypeFilter(e.target.value)}><option value="">All message types</option>{messageTypes.map(type => <option key={type}>{type}</option>)}</select></label></div>
    {!projectId ? <div className="panel empty"><MessageSquare size={26}/><h3>Choose a project to communicate</h3><p>Select an existing project or run the calculator collaboration demo. The demo creates its own project and dependent tasks.</p></div> : <>
      <div className="panel engine-form"><h3>Project participants</h3><p className="field-help">Agents join automatically when assigned project tasks. Add an agent to address it before execution.</p><div className="engine-actions"><select aria-label="Agent to add to project" value={newMember} onChange={e => setNewMember(e.target.value)}><option value="">Choose a simulated agent</option>{agents.filter(a => a.provider === 'simulated' && !members.includes(a.id)).map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select><button className="secondary" disabled={pending || !newMember} onClick={() => void act(async () => { await api(`/projects/${projectId}/agents`, { method: 'POST', body: JSON.stringify({ agent_id: newMember }) }); setNewMember('') })}><Plus size={14}/>Add participant</button><span className="section-note">{members.map(label).join(' · ') || 'No agent participants yet'}</span></div></div>
      <form className="panel engine-form" aria-label="Send project message" onSubmit={send}><h3>Send as You</h3><fieldset disabled={pending}><div className="form-grid"><label>Message type<select value={kind} onChange={e => { setKind(e.target.value as Message['type']); setCorrelation(null) }}><option value="direct">Direct instruction</option><option value="question">Question</option><option value="broadcast">Project broadcast</option>{correlation && <option value="reply">Reply to question</option>}</select></label><label>Recipient<select required={kind !== 'broadcast'} disabled={kind === 'broadcast'} value={recipient} onChange={e => setRecipient(e.target.value)}><option value="">Choose a project agent</option>{members.map(id => <option value={id} key={id}>{label(id)}</option>)}</select></label></div><label>Message content<textarea required maxLength={4000} rows={3} value={content} onChange={e => setContent(e.target.value)} placeholder="Instructions are applied by the agent's next active simulated task…"/></label>{correlation && <p className="field-help">Replying in thread {correlation.slice(0, 8)}</p>}<p className="field-help">Idle agents retain messages for their next project task. Questions receive replies during simulated execution. No background reply loops run.</p><button className="primary" type="submit" disabled={!content.trim() || (kind !== 'broadcast' && !recipient)}><Send size={14}/>Send message</button></fieldset></form>
      <div className="communication-columns"><section><div className="section-heading"><h2>Conversation threads <span>{messages.length}</span></h2>{loading && <span role="status" className="section-note">Updating messages…</span>}</div>{!messages.length ? <div className="panel empty"><h3>{loading ? 'Loading messages…' : 'No matching messages'}</h3><p>Direct messages, requests, replies and handoffs will appear here. Latest 200 matching messages are shown.</p></div> : [...threads].map(([id, thread]) => <article className="panel message-thread" key={id}><div className="thread-caption">THREAD {id.slice(0, 8)} · {agents.some(a=>a.provider!=='simulated'&&members.includes(a.id))?'REAL CLI / MIXED':'SIMULATED'}</div>{thread.map(message => <div className="message-item" key={message.id}><div className="message-heading"><strong>{label(message.sender)} <span>→ {label(message.recipient)}</span></strong><span className="badge">{message.type}</span></div><time>{new Date(message.timestamp).toLocaleString()}</time><p>{message.content}</p>{message.type === 'question' && message.recipient === 'user' && <button className="text-button" onClick={() => { setKind('reply'); setCorrelation(message.id); setRecipient(message.sender) }}>Reply to {label(message.sender)}</button>}</div>)}</article>)}</section><aside><section className="panel communication-status"><h2>Waiting agents</h2>{waiting.length ? waiting.map(wait => <div key={`${wait.project_id}:${wait.agent_id}`}><strong>{wait.agent_name || label(wait.agent_id)}</strong><p>Waiting for a response · timeout {wait.timeout_seconds}s</p><small>Since {new Date(wait.started_at).toLocaleTimeString()}</small></div>) : <p>No agents waiting for responses.</p>}</section><section className="panel communication-status"><h2>Task dependencies</h2>{projectTasks.length ? projectTasks.map(task => <div key={task.id}><strong>{task.title}</strong><p>{task.status} · {task.message}</p>{task.dependencies?.length ? task.dependencies.map(dep => <p key={dep.id}>← {dep.title} · {dep.status}</p>) : <small>No prerequisites</small>}</div>) : <p>No tasks in this project.</p>}</section></aside></div>
      <section className="panel engine-form"><h2>Relevant shared context</h2><p className="context-summary">{context?.summary || 'No shared context yet.'}</p><div className="context-entries">{context?.entries.map(entry => <details key={entry.key}><summary>{entry.kind} · {entry.key}</summary><p>{entry.summary}</p>{entry.value !== undefined && <pre>{JSON.stringify(entry.value, null, 2)}</pre>}</details>)}</div><details><summary>Add requirements, decision or interface contract</summary><ContextEditor pending={pending} save={value => act(async () => { await api(`/projects/${projectId}/context`, { method: 'PUT', body: JSON.stringify(value) }) })}/></details></section>
    </>}
  </section>
}

function ContextEditor({ pending, save }: { pending: boolean; save: (value: Record<string, unknown>) => Promise<void> }) {
  const [key, setKey] = useState('')
  const [kind, setKind] = useState('decision')
  const [summary, setSummary] = useState('')
  const [value, setValue] = useState('{}')
  const [capabilities, setCapabilities] = useState('')
  const [error, setError] = useState('')
  function submit(e: FormEvent) {
    e.preventDefault(); setError('')
    try { void save({ key, kind, summary, value: JSON.parse(value), capabilities: capabilities.split(',').map(c => c.trim()).filter(Boolean) }) }
    catch (e) { setError((e as Error).message) }
  }
  return <form aria-label="Shared context editor" onSubmit={submit}><fieldset disabled={pending}><div className="form-grid"><label>Context key<input required maxLength={100} pattern="[a-zA-Z0-9:_-]+" value={key} onChange={e => setKey(e.target.value)}/></label><label>Context kind<select value={kind} onChange={e => setKind(e.target.value)}><option value="decision">Decision</option><option value="requirements">Requirements</option><option value="contract">Interface contract</option></select></label></div><label>Concise summary<input required maxLength={800} value={summary} onChange={e => setSummary(e.target.value)}/></label><label>Context value (JSON)<textarea rows={3} required maxLength={8000} value={value} onChange={e => setValue(e.target.value)}/></label><label>Relevant capabilities (comma separated; blank means all)<input value={capabilities} onChange={e => setCapabilities(e.target.value)}/></label>{error && <p role="alert" className="task-error">{error}</p>}<button className="secondary" type="submit">Save shared context</button></fieldset></form>
}
