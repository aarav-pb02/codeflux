export type Status = 'draft' | 'active' | 'paused' | 'completed'
export type ProjectInput = { name: string; description: string; prompt: string; status: Status }
export type Project = ProjectInput & { id: string; created_at: string; updated_at: string }
export type Activity = { id: number; type: string; project_id: string; message: string; created_at: string }
export type Agent = { id: string; name: string; capabilities: string[]; status: 'idle' | 'working' | 'blocked' | 'failed' | 'disabled'; provider: string; enabled: boolean; simulated: boolean }
export type Message = { id: string; sequence: number; project_id: string; sender: string; recipient: string | null; type: 'direct' | 'broadcast' | 'question' | 'reply' | 'progress' | 'handoff'; content: string; timestamp: string; correlation_id: string }
export type WaitingAgent = { project_id: string; agent_id: string; agent_name: string; task_id: string | null; correlation_id: string | null; timeout_seconds: number; started_at: string }
export type SharedContext = { project_id: string; summary: string; entries: { key: string; kind: string; summary: string; value?: unknown; updated_at?: string }[] }
export type Task = { simulated?: boolean; execution_provider?: string; parent_task_id?: string | null; provider_runs?: { id:string; pid:number; provider:string; turn:number; status:string }[]; id: string; title: string; prompt: string; capability: string; project_id: string | null; requested_agent_id: string | null; agent_id: string | null; status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled' | 'interrupted'; progress: number; message: string; error: string | null; result: Record<string, unknown> | null; attempts: number; max_attempts: number; duration_seconds: number; failure_mode: string; created_at: string; started_at: string | null; finished_at: string | null; depends_on?: string[]; dependencies?: { id: string; title: string; status: string }[]; workflow?: string; history?: { attempt: number; agent_id: string; status: string; error: string | null; result: Record<string, unknown> | null }[] }
export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, { ...options, signal: options?.signal ?? AbortSignal.timeout(10000), headers: { 'Content-Type': 'application/json', ...options?.headers } })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = body?.detail
    const message = typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map((e: { loc: string[]; msg: string }) => `${e.loc.slice(1).join('.')}: ${e.msg}`).join('; ') : response.statusText
    throw new Error(`${response.status}: ${message || 'Request failed'}`)
  }
  return response.status === 204 ? undefined as T : response.json()
}
export type Repository = { id: string; project_id: string; path: string; base_branch: string; integration_branch: string; target_head?: string; branches?: string[]; is_demo: boolean; error?: string }
export type Workspace = { provider?: string; id: string; repository_id: string; project_id: string; task_id: string; task_title: string; agent_name: string; agent_id: string; branch: string; path: string; head: string; status: string; error: string | null }
export type FileRecord = { path: string; content: string; binary: boolean; exists: boolean; version: string }
export type WorkspaceState = Workspace & { files: { path: string; size: number }[]; changes: { path: string; status: string }[] }
export type Contribution = { provider?: string; id: string; workspace_id: string; project_id: string; task_title: string; agent_name: string; status: string; source_head: string; target_head: string; merge_commit: string | null; error: string | null; review_note: string; created_at: string }
export type ContributionDetail = Contribution & { current_source_head: string; current_target_head: string; integration_branch: string; changes: { path: string; status: string; diff: string }[] }
