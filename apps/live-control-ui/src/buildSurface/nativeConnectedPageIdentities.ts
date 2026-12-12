import type {NativeNamedClasses} from '../api/liveApi';

/** A view of admitted native names/classes, never an identity-matching authority. */
export type ConnectedPageIdentity={nodeId:string;label:string;names:string[];kind:'npc'|'location'};
export function connectedPageIdentities(packet:NativeNamedClasses,worldId:string):ConnectedPageIdentity[]{
 const {scope, identity, completeness} = packet;
 if(packet.schema !== 'dmb_native_named_classes_v1' || scope.managed_world_id !== worldId
  || scope.scope_mode !== 'world' || scope.campaign_id !== null
  || identity.space_id !== scope.native_world_id || identity.revision_id !== scope.revision_id
  || completeness.status !== 'complete') throw new Error('Existing Graph identities could not be checked completely. Refresh before choosing an existing object.');
 const result: ConnectedPageIdentity[] = [];
 for (const {id: nodeId, names, classes} of packet.objects) {
  if (!nodeId || !Array.isArray(names) || !names.length || !names.every(name => typeof name === 'string')
    || !Array.isArray(classes) || !classes.length || !classes.every(term => typeof term === 'string')) {
    throw new Error('The Graph returned an incomplete named identity.');
  }
  // Keep the editor's UTF-16 label ordering even when the server sorts by code point.
  const labels = [...names].sort();
  const entry = {nodeId, label: labels[0], names: labels};
  if (classes.includes('dnd5e:npc') || classes.includes('dungeonbuddy:character')) result.push({...entry, kind:'npc'});
  if (classes.includes('dnd5e:location')) result.push({...entry, kind:'location'});
 }
 return result;
}
