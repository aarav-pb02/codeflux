export type Status = 'draft' | 'active' | 'paused' | 'completed'
export type ProjectInput = { name: string; description: string; prompt: string; status: Status }
export type Project = ProjectInput & { id: string; created_at: string; updated_at: string }
export type Activity = { id: number; type: string; project_id: string; message: string; created_at: string }
export type Agent = { id: string; name: string; role: string; status: string; provider: string }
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
