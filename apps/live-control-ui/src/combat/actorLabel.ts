export function actorLabel(draft:{entities:ReadonlyArray<{id:string;name:string}>},id:string) {
  const index=draft.entities.findIndex(a=>a.id===id);
  const name=draft.entities[index]?.name;
  return draft.entities.some((a,i)=>i!==index&&a.name===name)?name+' · #'+(index+1):name;
}
