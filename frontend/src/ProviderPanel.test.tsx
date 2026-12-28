import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect,test,vi } from 'vitest'
import ProviderPanel from './ProviderPanel'

test('installed, unauthenticated and functional states remain distinct and can refresh',async()=>{
  let authenticated=false
  const fetch=vi.fn(async (_url:string,options?:RequestInit)=>{
    if(options?.method==='POST')authenticated=true
    return {ok:true,status:200,json:async()=>[
      {id:'codex',installed:true,authenticated:true,available:true,functional:false,status:'ready',reason:'Authenticated; execution not verified'},
      {id:'claude',installed:true,authenticated,available:authenticated,functional:authenticated,status:authenticated?'functional':'unauthenticated',reason:authenticated?'Real execution succeeded':'Login required',instructions:'claude auth login'},
      {id:'freebuff',installed:false,authenticated:null,available:false,functional:false,status:'unavailable',reason:'Adapter unavailable'}]}
  });vi.stubGlobal('fetch',fetch)
  render(<ProviderPanel/>)
  expect(await screen.findByText('ready')).toBeVisible()
  expect(screen.getByText('unauthenticated')).toBeVisible()
  expect(screen.getByText('claude auth login')).toBeVisible()
  await userEvent.click(screen.getByRole('button',{name:'Detect & refresh providers'}))
  expect(await screen.findByText('functional')).toBeVisible()
  expect(fetch).toHaveBeenCalledWith('/api/providers/refresh',expect.objectContaining({method:'POST'}))
})

test('provider detection shows actual errors without implying successful authentication',async()=>{
  vi.stubGlobal('fetch',vi.fn(async()=>({ok:false,status:503,json:async()=>({detail:'CLI inspection timed out'})})))
  render(<ProviderPanel/>)
  expect(await screen.findByRole('alert')).toHaveTextContent('CLI inspection timed out')
  expect(screen.queryByText('functional')).not.toBeInTheDocument()
})
