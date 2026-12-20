import type {PreparedRoster} from "../api/conversationLibraryApi";
import {refreshCardEncounter} from "./CardCombatLink";

// A receipt describes the roster at commit. Only the card can read its current count.
export function refreshPreparedRoster({world,prepared_roster}: {world:string;prepared_roster?:PreparedRoster}) {
  if (prepared_roster) refreshCardEncounter({
    worldId:world, documentId:prepared_roster.document_id, sceneId:prepared_roster.scene_id,
  });
}

export function PreparedRosterResult({receipt}: {receipt:PreparedRoster}) {
  const {outcome,roster_count:count} = receipt;
  const label = {created:"Created",updated:"Updated",reused:"Reused"}[outcome];
  return <p>{label} a roster with {count} {count === 1 ? "combatant" : "combatants"}.</p>;
}
