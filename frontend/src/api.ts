export type Status = 'draft' | 'active' | 'paused' | 'completed'
export type ProjectInput = { name: string; description: string; prompt: string; status: Status }
export type Project = ProjectInput & { id: string; created_at: string; updated_at: string }
export type Activity = { id: number; type: string; project_id: string; message: string; created_at: string }
export type Agent = { id: string; name: string; capabilities: string[]; status: 'idle' | 'working' | 'blocked' | 'failed' | 'disabled'; provider: string; enabled: boolean; simulated: boolean }
export type Task = { id: string; title: string; prompt: string; capability: string; project_id: string | null; requested_agent_id: string | null; agent_id: string | null; status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled' | 'interrupted'; progress: number; message: string; error: string | null; result: Record<string, unknown> | null; attempts: number; max_attempts: number; duration_seconds: number; failure_mode: string; created_at: string; started_at: string | null; finished_at: string | null; history?: { attempt: number; agent_id: string; status: string; error: string | null; result: Record<string, unknown> | null }[] }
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
