import {createHash} from 'node:crypto';
import {canonical} from '../shared/sourcePassageProtocol';

const action='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
const commandId='cccccccc-cccc-4ccc-8ccc-cccccccccccc';

export function authoredFixture(world='world-a',document='plan-a',conversation=action,pointer=1){
  const hash=(value:string)=>createHash('sha256').update(value).digest('hex');
  const capture={schema:'dmb_plan_authoring_capture_v1',idempotency_key:commandId,conversation_id:conversation,expected_pointer_revision:pointer,
    world_id:world,document_id:document,base_revision:7,base_content_sha256:'f'.repeat(64),draft_markdown:'Original.\n',
    editor_json:JSON.stringify({type:'doc',content:[{type:'paragraph',content:[{type:'text',text:'Original.'}]}]}),
    selection_json:JSON.stringify({type:'text',anchor:1,head:1}),from:1,to:1,draft_generation:2,selection_generation:3,
    target_kind:'insert_at_caret',selected_text:'',playable_target:null,draft_sha256:'',editor_sha256:'',selection_sha256:''};
  capture.draft_sha256=hash(capture.draft_markdown);capture.editor_sha256=hash(capture.editor_json);capture.selection_sha256=hash(capture.selection_json);
  const replacement='A possible visitor.\n';
  return {schema:'dmb_plan_authored_proposal_v1',capture,replacement_markdown:replacement,origin:{schema:'dmb_plan_jev_proposal_origin_v1',
    action_id:action,idempotency_key:commandId,action_request_fingerprint:'a'.repeat(64),action_fence:1,
    basis:{world_id:world,document_id:document,object_revision:7,work_revision_id:commandId,revision_n:4,content_sha256:'f'.repeat(64)},
    conversation_id:conversation,turn_id:commandId,product_attempt:1,expected_pointer_revision:pointer,context_receipt_sha256:'b'.repeat(64),
    execution_policy_sha256:'c'.repeat(64),capture_sha256:hash(canonical(capture)),controller_attempt_id:action,selection_event_id:commandId,
    expected_turn_revision:2,writer_attempt_id:action,writer_envelope_sha256:'d'.repeat(64),raw_reply_sha256:'e'.repeat(64),
    evidence_event_ids:[],replacement_markdown_sha256:hash(replacement)}};
}
