import { inspectCurrentWorldEntity } from '../api/liveApi';
import type { AuthoredGraphReferenceV1 } from '../api/types';
import { isValidGraphNodeId } from '../tiptap/references/runbookReferences';

/** Resolve the link and its detail together. Subsequent evidence reads use this exact pin. */
export async function readCurrentNativeObjectReference(worldId: string, nodeId: string, signal: AbortSignal) {
  if (!isValidGraphNodeId(nodeId)) throw new Error('This Graph reference has an invalid node ID.');
  const detail = await inspectCurrentWorldEntity(worldId, nodeId, signal);
  const pin = detail.scope;
  const identity = detail.entity?.identity;
  if (detail.schema !== 'dmb_native_graph_entity_v1' || pin?.managed_world_id !== worldId
    || pin.scope_mode !== 'world' || pin.campaign_id !== null || !pin.native_world_id || !pin.revision_id
    || !Number.isInteger(pin.binding_version) || pin.binding_version < 1
    || identity?.space_id !== pin.native_world_id || identity.revision_id !== pin.revision_id
    || identity.entity_id !== nodeId) throw new Error('The selected object did not match this World or reference.');
  if (!detail.entity.found) throw new Error('This object is unavailable in the current reviewed Graph.');
  const name = detail.entity.assertions.find(a => a.subject_entity_id === nodeId && a.predicate === 'dnd5e:name'
    && a.value.kind === 'literal' && typeof a.value.value === 'string')?.value;
  const reference: AuthoredGraphReferenceV1 = {
    schema: 'dmb_authored_graph_reference_v1', managed_world_id: worldId, native_world_id: pin.native_world_id,
    binding_version: pin.binding_version, graph_revision: pin.revision_id, node_id: nodeId,
    label: name?.kind === 'literal' && typeof name.value === 'string' ? name.value : nodeId,
  };
  return { reference, detail };
}
