import {getNativeGraphObjects} from '../api/liveApi';
import {isObjectIndexForWorld} from '../api/nativeGraphInspection';
import type {AuthoredGraphReferenceV1} from '../api/types';
import {isValidGraphNodeId} from '../tiptap/references/runbookReferences';

/** Document navigation resolves current objects; evidence citations keep their captured pin. */
export async function readCurrentNativeObjectReference(worldId:string,nodeId:string,signal:AbortSignal):Promise<AuthoredGraphReferenceV1> {
 if(!isValidGraphNodeId(nodeId))throw new Error('This Graph reference has an invalid node ID.');
 const catalog=await getNativeGraphObjects({managed_world_id:worldId,scope_mode:'world',campaign_id:null},signal);
 if(!isObjectIndexForWorld(catalog,worldId))throw new Error('The object catalogue did not match this World.');
 const object = catalog.objects.find(item => item.id === nodeId);
 if (!object) throw new Error('This object is unavailable in the current reviewed Graph.');
 const label = object.names[0] ?? nodeId;
 const pin=catalog.scope;
 return {schema:'dmb_authored_graph_reference_v1',managed_world_id:pin.managed_world_id,native_world_id:pin.native_world_id,binding_version:pin.binding_version,graph_revision:pin.revision_id,node_id:nodeId,label};
}
