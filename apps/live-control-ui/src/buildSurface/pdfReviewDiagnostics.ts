import {getNativeGraphAccessGeneration, NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT} from '../api/liveTransport'
import type {OperationTrace} from '../planSurface/components/TraceExplorer'

// Only for the immediate same-tab transition. No trace in history.state,
// the saved review, localStorage or the URL.
let pending: OperationTrace | undefined
let transition: Event | undefined
const navigation = (window as Window & {navigation?: EventTarget}).navigation
function leave(event: Event) {
  if (event !== transition) clear()
}
function clear() {
  transition = undefined
  navigation?.removeEventListener('navigate', clear)
  window.removeEventListener('popstate', leave)
  window.removeEventListener('hashchange', clear)
  pending = undefined
  window.removeEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, clear)
  window.removeEventListener('pagehide', clear)
}
export function passReviewTrace(trace: OperationTrace, epoch: number, event?: PopStateEvent) {
  if (epoch !== getNativeGraphAccessGeneration()) return
  pending = trace
  transition = event
  navigation?.addEventListener('navigate', clear)
  window.addEventListener('popstate', leave)
  window.addEventListener('hashchange', clear)
  window.addEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, clear)
  window.addEventListener('pagehide', clear)
}
export function claimReviewTrace(world: string, id: string) {
  const item = pending
  if (item?.world_id !== world || item.operation !== 'Statblock extraction · '+id) return
  clear()
  return item
}
