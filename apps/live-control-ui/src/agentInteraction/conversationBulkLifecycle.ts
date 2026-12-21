import {changeConversationLifecycle, type ConversationLifecycleOperation} from '../api/conversationLibraryApi';
import {libraryNotice} from './conversationLibraryFeedback';
import {LiveApiError} from '../api/liveApi';

export type BulkConversationOperation = Extract<ConversationLifecycleOperation, 'trash' | 'restore' | 'delete'>;

export interface BulkConversationTarget {
  conversationId: string;
  title: string;
  commandId: string;
}

export interface BulkConversationPlan {
  worldId: string;
  operation: BulkConversationOperation;
  pointer: { revision: number; activeId: string | null };
  unconfirmedCommandId?: string;
  targets: readonly BulkConversationTarget[];
}

export interface BulkConversationResult {
  applied: BulkConversationTarget[];
  failed: { target: BulkConversationTarget; reason: string }[];
  stopped: BulkConversationTarget[];
  retry: BulkConversationPlan | null;
}

/** Execute existing pointer-checked commands serially. An unconfirmed result
 * must be retried with the same target, command ID, and expected pointer. */
export async function runBulkConversationLifecycle(
  plan: BulkConversationPlan,
  isCurrent: () => boolean,
  change = changeConversationLifecycle,
): Promise<BulkConversationResult> {
  const result: BulkConversationResult = {applied: [], failed: [], stopped: [], retry: null};
  let pointer = plan.pointer;
  for (const [index, target] of plan.targets.entries()) {
    if (!isCurrent()) {
      result.stopped = plan.targets.slice(index);
      break;
    }
    let replay = plan.unconfirmedCommandId === target.commandId;
    try {
      const command = {
        world_id: plan.worldId,
        conversation_id: target.conversationId,
        command_id: target.commandId,
        expected_pointer_revision: pointer.revision,
        expected_active_conversation_id: pointer.activeId,
      };
      const submit = () => change(command, plan.operation);
      const receipt = await submit().catch(reason => {
        const interrupted = reason instanceof TypeError ||
          (reason instanceof LiveApiError && [502, 504].includes(reason.status));
        if (!replay && plan.operation === 'delete' && interrupted && isCurrent()) {
          replay = true;
          return submit();
        }
        throw reason;
      });
      result.applied.push(target);
      pointer = {revision: receipt.pointer_revision, activeId: receipt.active_conversation_id};
    } catch (reason) {
      const remaining = plan.targets.slice(index + 1);
      if (!replay && reason instanceof LiveApiError && [401, 403, 404, 409, 422].includes(reason.status)) {
        result.failed.push({target, reason: libraryNotice("change",reason)});
        if (reason.status === 404) continue;
        result.stopped = remaining;
      } else {
        result.stopped = [target, ...remaining];
        result.retry = {...plan, pointer, targets: result.stopped,
          unconfirmedCommandId: plan.operation === 'delete' ? target.commandId : undefined};
      }
      break;
    }
  }
  return result;
}
