import './DocumentDestination.css'
import { useId, useLayoutEffect, useRef, useState, type ComponentProps } from 'react'
import type {BuildQuestionReply} from '../api/types'

type Reply = (reply: BuildQuestionReply) => void

/** Grow in the transcript, including after restored notes or a narrower dock. */
export function WorkbookTextArea(props:ComponentProps<'textarea'>) {
  const ref=useRef<HTMLTextAreaElement>(null)
  useLayoutEffect(()=>{
    const node=ref.current
    if(!node)return
    let width=-1
    const grow=()=>{
      const next=node.getBoundingClientRect().width
      if(!next)return
      width=next
      node.style.height='auto'
      node.style.height=`${node.scrollHeight+node.offsetHeight-node.clientHeight}px`
    }
    grow()
    if(typeof ResizeObserver==='undefined')return
    const observer=new ResizeObserver(()=>{if(node.getBoundingClientRect().width!==width)grow()})
    observer.observe(node)
    return()=>observer.disconnect()
  },[props.value])
  return <textarea {...props} ref={ref}/>
}

export type QuestionCard = {
  onDraft?:(turn:string, present:boolean)=>void
  question: import('../api/conversationLibraryApi').UserQuestion
  world: string
  send: (message:string, answer:import('../api/types').QuestionAnswer) => boolean | void
}

function QuestionOptions({card}: {card: QuestionCard}) {
  const {question: {preview, consequence, choices, question_turn}, world, send} = card
  const labels = choices.map(c => [c.name,c.kind,c.detail].filter(Boolean).join(' · '))
  return <>
    <p>{preview}</p>
    {choices.length ? <p>{consequence}</p>
      : card.question.no_match && <p>I couldn’t verify a new match. Try a different hint.</p>}
    {choices.map((c,i) => <div className="conversation-workbook__match" key={c.key}>
      <button type="button" onClick={()=>send(labels[i], {question_turn, action:'select', key:c.key})}>
        <strong>{c.name}</strong>
        <span>{[c.kind === 'object' && c.detail ? '' : c.kind, c.detail].filter(Boolean).join(' · ')}</span>
      </button>
      {c.view && <a target="_blank" rel="noopener noreferrer" aria-label={'View ' + labels[i]}
        href={c.view.path + '?' + new URLSearchParams({world, [c.view.parameter]:c.view.id})}>View ↗</a>}
    </div>)}
    {choices.length > 0 && <button type="button" onClick={()=>send('None of these',
      {question_turn, action:'reject'})}>None of these</button>}
    {new Set(labels.map(s=>s.toLowerCase())).size < choices.length &&
      <p>Some records look alike. Open View to check them before choosing.</p>}
  </>
}

export function ChoiceQuestion({question, options, disabled, onReply, choiceUnavailable, choiceRequests, askUser}: {
  askUser?: QuestionCard
  question: string; options: string[]; choiceRequests?: string[]; disabled: boolean; onReply?: Reply; choiceUnavailable?: string
}) {
  const [answer, setAnswer] = useState('')
  const onDraft=askUser?.onDraft
  const turn=askUser?.question.question_turn
  const writing=!!answer
  useLayoutEffect(()=>{
    if (!writing || !turn || !onDraft) return
    onDraft(turn,true)
    return ()=>onDraft(turn,false)
  },[writing,turn,onDraft])
  const choiceId = useId()
  const previewing = askUser?.question.mode === 'preview_title'
  const editing = askUser?.question.mode === 'edit_title'
  const locating = askUser?.question.mode === 'edit_location'
  const searching = askUser?.question.mode === 'search'
  return <fieldset className="conversation-workbook" disabled={disabled || (!onReply && !askUser)}>
    <legend>{question}</legend>
    <div className="conversation-workbook__choices">
      {askUser ? <QuestionOptions card={askUser}/> : options.map((option, index) => {
        const request = choiceRequests?.[index]
        const descriptionId = request ? `${choiceId}-${index}` : undefined
        return <div key={option}>
          {request && <p id={descriptionId}>{request}</p>}
          <button type="button" disabled={!!choiceUnavailable}
            aria-describedby={descriptionId}
            onClick={() => onReply?.({option_index:index})}>{option}</button>
        </div>
      })}
    </div>
    {choiceUnavailable && !disabled && <p>{choiceUnavailable}</p>}
    <WorkbookTextArea aria-label={locating ? "Edit location" : editing || previewing ? "Document title" : searching ? "Search hint" : "Your answer"}
      maxLength={searching ? 256 : undefined}
      placeholder={locating ? "Describe where the change belongs" : editing || previewing ? "Exact title of the saved document" : searching ? "Name or distinguishing detail" : "Or write your own answer"} value={answer}
      onChange={event => setAnswer(event.target.value)} />
    <button type="button" disabled={!answer.trim() || !!choiceUnavailable}
      onClick={()=>{
        if (!askUser) return onReply?.({answers:[answer.trim()]})
        const accepted=askUser.send(answer.trim(), {question_turn:askUser.question.question_turn, action:searching?'search':'text'})
        if (accepted===true) setAnswer('')
      }}>{previewing?'Show preview':editing || locating?'Apply edit':searching?'Search again':'Send answer'}</button>
    {askUser && <button type="button" onClick={()=>askUser.send('Cancel request',
      {question_turn:askUser.question.question_turn, action:'cancel'})}>Cancel request</button>}
  </fieldset>
}

export function ConversationQuestion({askUser, disabled}: {askUser:QuestionCard;disabled:boolean}) {
  const {question, send} = askUser
  if (question.choices.length && question.choices.every(c => c.view === null &&
      (c.kind === 'Campaign' || c.kind === 'Create separate copy'))) {
    const question_turn = question.question_turn
    return <fieldset className="document-destination" disabled={disabled}>
      <legend>{question.prompt}</legend>
      <div>{question.preview}</div>
      <div className="document-destination__choices">
        {question.choices.map(c => <button type="button" key={c.key}
          onClick={() => send([c.name,c.kind,c.detail].filter(Boolean).join(' · '),
            {question_turn, action:'select', key:c.key})}>
          Save to {c.name}{c.detail && <span> · {c.kind} ({c.detail})</span>}
        </button>)}
        <button type="button" onClick={() => send('Cancel request', {question_turn,action:'cancel'})}>Cancel</button>
      </div>
    </fieldset>
  }
  if (askUser.question.mode === 'preview') {
    const {question: {question_turn, prompt, preview, consequence}, send} = askUser
    return <fieldset className="conversation-workbook" disabled={disabled}>
      <legend>{prompt}</legend>
      <p>{preview}</p>
      <p>{consequence}</p>
      <div className="conversation-workbook__choices">
        <button type="button" onClick={() => send('Apply', {question_turn, action:'apply'})}>Apply</button>
        <button type="button" onClick={() => send('Dismiss', {question_turn, action:'cancel'})}>Dismiss</button>
      </div>
    </fieldset>
  }
  return <ChoiceQuestion question={askUser.question.prompt}
      options={[]} disabled={disabled} askUser={askUser}/>
}
