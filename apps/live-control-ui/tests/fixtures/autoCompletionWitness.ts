import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {automaticAuthoringCompletionMatches} from '../../src/planSurface/components/BuildComposeProposal';
import {canonical} from '../../src/shared/sourcePassageProtocol';

const data=JSON.parse(readFileSync(0,'utf8'));
const digest=createHash('sha256').update(canonical(data.record.proposal)).digest('hex');
const missing=structuredClone(data.turn);missing.knowledge_context.completion=null;
const altered=structuredClone(data.turn);altered.knowledge_context.completion.reservation_sha256='f'.repeat(64);
process.stdout.write(JSON.stringify({digest,correct:automaticAuthoringCompletionMatches(data.record,data.turn,digest),
  missing:automaticAuthoringCompletionMatches(data.record,missing,digest),altered:automaticAuthoringCompletionMatches(data.record,altered,digest)}));
