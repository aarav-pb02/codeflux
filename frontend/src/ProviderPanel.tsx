import { useEffect, useState } from 'react'
import { api } from './api'

type Provider = { id: string; installed: boolean; authenticated: boolean | null; available: boolean; functional: boolean; status: string; reason: string; instructions?: string }
export default function ProviderPanel({ refresh }: { refresh?: () => Promise<void> }) {
  const [items,setItems]=useState<Provider[]>([])
  const [error,setError]=useState('')
  const [pending,setPending]=useState(false)
  useEffect(() => { let active=true; void api<Provider[]>('/providers',{signal:AbortSignal.timeout(60000)}).then(value=>{if(active)setItems(value)}).catch(e=>{if(active)setError(e.message)}); return()=>{active=false} },[])
  async function detect() {
    setPending(true);setError('')
    try { setItems(await api('/providers/refresh',{method:'POST',signal:AbortSignal.timeout(60000)})); await refresh?.() }
    catch(e){setError((e as Error).message)}finally{setPending(false)}
  }
  return <section className="panel settings-panel"><div className="section-heading"><h2>Provider availability</h2><button className="secondary" disabled={pending} onClick={()=>void detect()}>{pending?'Detecting…':'Detect & refresh providers'}</button></div>{error&&<p className="task-error" role="alert">{error}</p>}{!items.length&&!error&&<p role="status">Detecting installed providers…</p>}{items.map(item=><article key={item.id} className="provider-status"><strong>{item.id} <span className="badge">{item.status}</span></strong><p>{item.reason}</p>{item.id!=='simulated'&&<p className="footnote">Installed: {item.installed?'yes':'no'} · Authenticated: {item.authenticated===null?'unknown':item.authenticated?'yes':'no'} · Real execution verified: {item.functional?'yes':'no'}</p>}{!item.available&&item.instructions&&<code>{item.instructions}</code>}</article>)}<p className="footnote">Login checks do not prove execution. Functional means a real structured CLI request succeeded. Credentials stay with the provider CLI. Refresh after installing or signing in.</p></section>
}
