import './BuddyEvidence.css'
import { useState } from 'react'
type Component = { pointer: string; label: string; value: unknown }
const pointerPart = (key: string) => key.replace(/~/g, '~0').replace(/\//g, '~1')
function components(body: Record<string, unknown>): Component[] {
  return Object.entries(body).flatMap(([key, value]) => {
    if (['input', 'messages', 'tools'].includes(key) && Array.isArray(value)) {
      return value.map((item, i) => ({ pointer: `/${pointerPart(key)}/${i}`,
        label: `${key === 'tools' ? 'Tool' : 'Message'} ${i + 1}${item?.role ? ` · ${item.role}` : item?.type ? ` · ${item.type}` : ''}`,
        value: item }))
    }
    return [{ pointer: `/${pointerPart(key)}`, label: key === 'instructions' ? 'System instructions' : key, value }]
  })
}
/** Decode message content for display only; captured strings and bytes stay untouched. */
function readable(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(readable)
  if (value !== null && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([key, item]) => {
    if (key === 'content' && typeof item === 'string') {
      try {
        const parsed: unknown = JSON.parse(item)
        if (parsed !== null && typeof parsed === 'object') return [key, readable(parsed)]
      } catch { /* Ordinary message prose remains text. */ }
    }
    return [key, readable(item)]
  }))
  return value
}
function format(value: unknown, raw: boolean): string {
  if (typeof value === 'string') {
    if (raw) return value
    try {
      const parsed: unknown = JSON.parse(value)
      if (parsed !== null && typeof parsed === 'object') return JSON.stringify(readable(parsed), null, 2)
    } catch { /* Ordinary prompt prose is displayed verbatim. */ }
    return value
  }
  return JSON.stringify(raw ? value : readable(value), null, 2)
}

function buildPacketSections(parts: Component[]): Component[] {
  const structured = parts.filter(item => item.pointer === '/input' || item.pointer === '/state')
  return structured.flatMap(item => {
    let value = item.value
    if (typeof value === 'string') {
      try { value = JSON.parse(value) } catch { return [] }
    }
    if (value === null || typeof value !== 'object' || Array.isArray(value)) return []
    const packet = value as Record<string, unknown>
    if (typeof packet.schema !== 'string' || !packet.schema.startsWith('dmb_build_jev_')) return []
    const worldContext = Object.fromEntries(
      ['source_basis', 'graph_scope', 'initialClaimPacket', 'exposure', 'related_authored_pages']
        .filter(key => key in packet).map(key => [key, packet[key]]),
    )
    return [
      { pointer: item.pointer + '/user_question', label: 'Current request', value: packet.user_question },
      { pointer: item.pointer + '/dialogue_reference', label: 'Conversation history', value: packet.dialogue_reference },
      { pointer: item.pointer + '/world-context', label: 'World context',
        value: Object.keys(worldContext).length ? worldContext : undefined },
    ].filter(section => section.value !== undefined && section.value !== null)
  })
}

function retainedMessageSections(parts: Component[]): Component[] {
  const frames = new Map<string, Component[]>()
  const grouped = new Set<string>()
  const currentRequest = '/retained/current-request'
  let nativeQuestion: string | undefined
  const add = (pointer: string, label: string, value: unknown) => {
    const group = frames.get(pointer) ?? []
    group.push({ pointer, label, value })
    frames.set(pointer, group)
  }
  for (const item of parts) {
    if (!item.pointer.startsWith('/input/') && !item.pointer.startsWith('/messages/')) continue
    if (!item.value || typeof item.value !== 'object' || !('content' in item.value)
        || typeof item.value.content !== 'string') continue
    let packet: Record<string, unknown>
    try {
      const value: unknown = JSON.parse(item.value.content)
      if (!value || typeof value !== 'object' || Array.isArray(value)) continue
      packet = value as Record<string, unknown>
    } catch { continue }
    if (typeof packet.request_now === 'string' && Object.keys(packet).length === 1) {
      add(currentRequest, 'Current request', packet.request_now)
    } else if (typeof packet.conversation_turn === 'string' && typeof packet.conversation === 'string') {
      const role = 'role' in item.value && item.value.role === 'assistant' ? 'Buddy' : 'You'
      add('/retained/conversation-history', 'Conversation history', role + '\n' + packet.conversation)
    } else if ('build_work' in packet || 'native_body_evidence' in packet
        || 'native_statements' in packet || 'native_assertions' in packet) {
      add('/retained/world-context', 'World context', packet)
      if ('native_body_evidence' in packet && 'native_statements' in packet && 'native_assertions' in packet
          && typeof packet.user_question === 'string') nativeQuestion = packet.user_question
    } else {
      continue
    }
    grouped.add(item.pointer)
  }
  if (!frames.has(currentRequest) && nativeQuestion !== undefined) {
    add(currentRequest, 'Current request', nativeQuestion)
  }
  return parts.filter(item => !grouped.has(item.pointer)).concat(
    [...frames.values()].filter(group => group.length).map(group => ({
      ...group[0],
      value: group.every(item => typeof item.value === 'string')
        ? group.map(item => item.value).join('\n\n')
        : group.map(item => item.value),
    })),
  )
}

/** Presentation of an actual captured request; callers own identity and authorization. */
export function PreparedRequestInspector({ payloadJson, previousPayloadJson }: { payloadJson: string; previousPayloadJson?: string }) {
  const [selected, setSelected] = useState<string | null>(null)
  const [activeSection, setActiveSection] = useState<string | null>(null)
  const [raw, setRaw] = useState(false)
  const body = JSON.parse(payloadJson) as Record<string, unknown>
  const parts = components(body)
  const part = parts.find(item => item.pointer === selected)
  const previousParts = previousPayloadJson ? components(JSON.parse(previousPayloadJson)) : []
  const changes = previousPayloadJson ? [...new Set([...previousParts.map(item => item.pointer), ...parts.map(item => item.pointer)])].flatMap(pointer => {
    const before = previousParts.find(item => item.pointer === pointer)
    const after = parts.find(item => item.pointer === pointer)
    if (before && after && JSON.stringify(before.value) === JSON.stringify(after.value)) return []
    return [{ pointer, before, after, kind: !before ? 'Added' : !after ? 'Removed' : 'Changed' }]
  }) : []
  const messages = parts.filter(item => item.pointer.startsWith('/input/') || item.pointer.startsWith('/messages/')
    || ((item.pointer === '/input' || item.pointer === '/messages') && typeof item.value === 'string'))
  const systemMessages = messages.filter(item => item.value !== null && typeof item.value === 'object'
    && !Array.isArray(item.value) && 'role' in item.value && item.value.role === 'system')
  const otherMessages = messages.filter(item => !systemMessages.includes(item))
  const labels = new Map([
    ['/conversation_history', 'Conversation history'], ['/world_context', 'World context'],
    ['/current_request', 'Current request'], ['/state', 'State'], ['/questions', 'Questions'],
    ['/input', 'Input'], ['/messages', 'Messages'],
  ])
  const sections = [
    ...parts.filter(item => item.pointer === '/instructions'),
    ...systemMessages.map(item => ({ ...item, label: 'System instructions · ' + item.label })),
    ...parts.filter(item => ['/conversation_history', '/world_context', '/current_request'].includes(item.pointer)),
    ...otherMessages,
    ...parts.filter(item => item.pointer === '/state' || item.pointer === '/questions'),
  ].map(item => ({ ...item, label: labels.get(item.pointer) ?? item.label }))
  if (sections.length === 0) sections.push({ pointer: '', label: 'Captured input', value: body })
  const settingKeys = new Set([
    'model', 'reasoning', 'reasoning_effort', 'service_tier', 'stream', 'temperature',
    'top_p', 'max_output_tokens', 'max_completion_tokens', 'max_tokens', 'text',
    'response_format', 'tool_choice', 'parallel_tool_calls', 'store',
  ])
  const settings = Object.fromEntries(Object.entries(body).filter(([key]) => settingKeys.has(key)))
  const navigation = [...retainedMessageSections(sections), ...buildPacketSections(parts)]
  if (Object.keys(settings).length) {
    navigation.push({ pointer: '/model-settings', label: 'Model settings', value: settings })
  }
  const visibleSection = navigation.find(item => item.pointer === activeSection)
  const inputText = (value: unknown) => {
    if (value && typeof value === 'object' && !Array.isArray(value) && 'content' in value) {
      const message = value as Record<string, unknown>
      const details = Object.fromEntries(Object.entries(message).filter(([key]) => key !== 'role' && key !== 'content'))
      if (Object.keys(details).length) return format({ content: message.content, ...details }, false)
      return format(message.content, false)
    }
    return format(value, false)
  }
  return <div className="buddy-prompt">
    <div className="buddy-prompt__layout">
      <nav aria-label="Prompt sections">
        <button type="button" aria-pressed={!visibleSection} onClick={() => setActiveSection(null)}>Full prompt</button>
        {navigation.map(item => <button key={item.pointer} type="button"
          aria-pressed={visibleSection === item} onClick={() => setActiveSection(item.pointer)}>{item.label}</button>)}
      </nav>
      <section aria-label="Captured request" className="buddy-prompt__readable">
        {(visibleSection ? [visibleSection] : sections).map(item => <section key={item.pointer}>
          <h5>{item.label}</h5><pre tabIndex={0}>{inputText(item.value)}</pre>
        </section>)}
      </section>
    </div>
    <details className="buddy-prompt__disclosure">
      <summary>Request details and exact JSON</summary>
      <p>Captured request configuration and tool definitions.</p>
      <div className="buddy-prompt__toolbar"><button type="button" onClick={() => setSelected(null)}>Show full request</button>
        <label><input type="checkbox" checked={raw} onChange={event => setRaw(event.target.checked)} /> Exact JSON bytes</label></div>
      <div className="buddy-prompt__layout">
        <nav aria-label="Request components">{parts.map(item => <button key={item.pointer} type="button" aria-pressed={selected === item.pointer}
          onClick={() => setSelected(item.pointer)}>{item.label}<small>{item.pointer}</small></button>)}</nav>
        <section aria-label="Request details"><h5>{part ? part.label : 'Full composed request'}</h5>
          <pre tabIndex={0}>{part ? format(part.value, raw) : raw ? payloadJson : format(body, false)}</pre>
        </section>
      </div>
    </details>
    {previousPayloadJson && <details aria-label="Changes since previous model call" className="buddy-prompt__changes buddy-prompt__disclosure">
      <summary>Changes since previous captured call</summary>
      {changes.map(change => <details key={change.pointer} className={`buddy-prompt__disclosure buddy-prompt__change buddy-prompt__change--${change.kind.toLowerCase()}`}>
        <summary>{change.kind} · {change.after?.label ?? change.before?.label} · {change.pointer}</summary>
        {change.before && <div className="buddy-prompt__removed"><h6>Before</h6><pre>{format(change.before.value, raw)}</pre></div>}
        {change.after && <div className="buddy-prompt__added"><h6>Now</h6><pre>{format(change.after.value, raw)}</pre></div>}
      </details>)}
    </details>}
  </div>
}
