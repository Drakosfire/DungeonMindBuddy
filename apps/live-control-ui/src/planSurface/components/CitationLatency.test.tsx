import {act, cleanup, fireEvent, render, screen, waitFor} from '@testing-library/react'
import {afterEach, expect, it, vi} from 'vitest'
import {startReadWave} from '../../api/inFlightReads'
import {SourceCitationEvidence, type CitationChoice} from './SourceCitationEvidence'

afterEach(()=>{ cleanup(); vi.useRealTimers() })

function answer(load: CitationChoice['load'], scope='alice/chat', warmFirst=true, retainText=true) {
  const choices = [1,2].map(number=>({
    key:String(number),number,title:'Source',label:'Read '+number,kind:'section' as const,
    retainText,load:()=>load(),
  }))
  return <SourceCitationEvidence evidenceScope={scope} warmFirst={warmFirst} identity="world/turn/pins"
    statements={[{choices}]}/>
}
const click=(n=1)=>fireEvent.click(screen.getByRole('button',{name:'Read '+n}))

it('warms one eligible text, shares its pending read and reuses verified results when switching',async()=>{
  let finish!:(text:string)=>void
  const load=vi.fn().mockImplementationOnce(()=>new Promise<string>(resolve=>{finish=resolve}))
    .mockResolvedValue('second')
  render(answer(load))
  await waitFor(()=>expect(load).toHaveBeenCalledTimes(1))
  expect(screen.queryByRole('region')).toBeNull()
  click()
  finish('first')
  await screen.findByText('first')
  click(2)
  await screen.findByText('second')
  click()
  await screen.findByText('first')
  expect(load).toHaveBeenCalledTimes(2)
})

it('drops failures, previous principals and previous read waves',async()=>{
  const load=vi.fn().mockRejectedValueOnce(Error('access changed')).mockResolvedValue('verified')
  const view=render(answer(load,'alice',false))
  click()
  await screen.findByText(/exact cited section is unavailable/)
  click()
  click()
  await screen.findByText('verified')
  view.rerender(answer(load,'bob',false))
  expect(screen.queryByText('verified')).toBeNull()
  click()
  await screen.findByText('verified')
  act(()=>startReadWave())
  expect(screen.queryByText('verified')).toBeNull()
  click()
  await screen.findByText('verified')
  expect(load).toHaveBeenCalledTimes(4)
})

it('expires verified text and leaves non-text and inactive disclosures cold',async()=>{
  vi.useFakeTimers()
  const load=vi.fn().mockResolvedValue('verified')
  const view=render(answer(load,'alice',true,false))
  await act(()=>vi.advanceTimersByTimeAsync(150))
  view.rerender(answer(load,'bob',false))
  await act(()=>vi.advanceTimersByTimeAsync(150))
  expect(load).not.toHaveBeenCalled()
  await act(async()=>{click()})
  click()
  await act(()=>vi.advanceTimersByTimeAsync(60_001))
  await act(async()=>{click()})
  expect(load).toHaveBeenCalledTimes(2)
})

it('prepares just the focused citation on an older reply and cancels a passing hover',async()=>{
  vi.useFakeTimers()
  const load=vi.fn().mockResolvedValue('verified')
  render(answer(load,'alice',false))
  const marker=screen.getByRole('button',{name:'Read 2'})
  fireEvent.mouseEnter(marker)
  fireEvent.mouseLeave(marker)
  await act(()=>vi.advanceTimersByTimeAsync(150))
  expect(load).not.toHaveBeenCalled()
  fireEvent.focus(marker)
  await act(()=>vi.advanceTimersByTimeAsync(150))
  expect(load).toHaveBeenCalledTimes(1)
  await act(async()=>{click(2)})
  expect(screen.getByText('verified')).toBeVisible()
  expect(load).toHaveBeenCalledTimes(1)
})

it('invalidates a prepared source without background rereads on each edit',async()=>{
  vi.useFakeTimers()
  const load=vi.fn().mockResolvedValue('verified')
  render(answer(load))
  await act(()=>vi.advanceTimersByTimeAsync(150))
  act(()=>startReadWave())
  await act(()=>vi.advanceTimersByTimeAsync(150))
  expect(load).toHaveBeenCalledTimes(1)
  await act(async()=>{click()})
  expect(load).toHaveBeenCalledTimes(2)
})

it('does not retain unscoped PDF reads in the title disclosure',async()=>{
  const load=vi.fn().mockResolvedValue({pngBase64:'iVBORw0KGgo',title:'PDF excerpt'})
  const pdf:CitationChoice={key:'pdf',number:1,title:'PDF',label:'Read 1',kind:'section',load}
  render(<SourceCitationEvidence prefetchTitles identity="trace" statements={[{choices:[pdf]}]}/>)
  click()
  await screen.findByRole('img')
  click()
  click()
  await screen.findByRole('img')
  expect(load).toHaveBeenCalledTimes(2)
})

it('discards pending and settled chat reads on hide',async()=>{
  let finish!:(text:string)=>void
  const load=vi.fn().mockImplementationOnce(()=>new Promise<string>(resolve=>{finish=resolve}))
    .mockResolvedValue('verified')
  const hidden=vi.spyOn(document,'hidden','get').mockReturnValue(true)
  try {
    render(answer(load,'alice',false))
    click()
    await waitFor(()=>expect(load).toHaveBeenCalledTimes(1))
    fireEvent(document,new Event('visibilitychange'))
    await act(async()=>finish('stale'))
    expect(screen.queryByText('stale')).toBeNull()
    click()
    await screen.findByText('verified')
    fireEvent(document,new Event('visibilitychange'))
    expect(screen.queryByText('verified')).toBeNull()
    click()
    await screen.findByText('verified')
    expect(load).toHaveBeenCalledTimes(3)
  } finally { hidden.mockRestore() }
})
