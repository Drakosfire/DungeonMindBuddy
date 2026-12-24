import {act,fireEvent,render,screen} from '@testing-library/react'
import {expect,it,vi} from 'vitest'
import {authenticatedApiFetch,NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT} from '../api/liveTransport'
import {VisualDiagnostics} from './VisualDiagnostics'
vi.mock('../api/liveTransport',async original => ({
  ...await original<typeof import('../api/liveTransport')>(),authenticatedApiFetch:vi.fn()
}))

it('reads only on demand, shows gaps and drops results on access change', async () => {
  const asset = 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'
  vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({
    response:Response.json({asset_id:asset,visual:{state:'complete',attempts:2,records:[{
      attempt:2,trace:{schema:'buddy_operation_trace_v1',operation:'Visual reading · '+asset,calls:[],gaps:[]}
    }]}})
  } as Awaited<ReturnType<typeof authenticatedApiFetch>>)
  render(<VisualDiagnostics assetId={asset}/>)
  expect(authenticatedApiFetch).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('Visual reading trace'))
  expect(await screen.findByText(/1 of 2 attempts captured/)).toBeTruthy()
  expect(screen.getByText('Explore trace')).toBeTruthy()
  fireEvent(screen.getByText('Explore trace').closest('details')!, new Event('toggle'))
  expect(authenticatedApiFetch).toHaveBeenCalledTimes(1)
  act(()=>{window.dispatchEvent(new Event(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT))})
  expect(screen.queryByText('Explore trace')).toBeNull()
})
