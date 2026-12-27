import {useLayoutEffect, useRef, useState} from "react";
import {playFieldKey, watchDocumentReceipts} from "../agentInteraction/documentReceipt";
import {getWorldPlayRun} from "../api/liveApi";
import type {WorldPlayRunRecordV2} from "../api/types";
import type {PreparedTablesBinding} from "../preparedTables/preparedTablesProjection";

function outsideNotes(run:WorldPlayRunRecordV2) {
  const stable={...run,run_revision:0,updated_at:"",progress:{...run.progress,notes_by_element_id:{}}};
  return JSON.stringify(stable, (_,value) => {
    if (!value || typeof value !== "object" || Array.isArray(value)) return value;
    return Object.fromEntries(Object.keys(value).sort().map(k=>[k,value[k]]));
  });
}

// Subscribe during opening too. A receipt is a hint, never an editable snapshot.
export function useSceneNoteRefresh(world:string|null, id:string|null,
  binding:PreparedTablesBinding|null, held:boolean) {
  const [pending,setPending]=useState<{failed:boolean}|null>(null);
  const mounted=useRef(binding?.run);
  useLayoutEffect(()=>{mounted.current=binding?.run;},[binding?.run]);
  useLayoutEffect(()=>{
    setPending(null);
    if (!world || !id) return;
    return watchDocumentReceipts(world,playFieldKey(id,"scene_note"),(_world,_key,revision)=>{
      // History can remount after the Run loads. Keep its settled field available
      // when the same edit is already present. Never cancel another pending read.
      const run=mounted.current;
      if (run && run.world_id===world && run.run_id===id && revision!==undefined && revision<=run.run_revision) return;
      setPending({failed:false});
    });
  },[world,id]);

  useLayoutEffect(()=>{
    if (!pending || pending.failed || !binding || binding.blocked || held) return;
    const {run,onRun}=binding;
    if (run.run_id!==id || run.world_id!==world) return;
    let current=true;
    getWorldPlayRun(id,world).then(next=>{
      if (!current) return;
      if (next.run_revision<run.run_revision || outsideNotes(next)!==outsideNotes(run))
        throw new Error("The session changed outside scene notes");
      if (next.run_revision>run.run_revision) onRun(next);
      setPending(null);
    }).catch(()=>{if(current)setPending({failed:true});});
    return ()=>{current=false;};
  },[world,id,pending,binding,held]);
  return pending;
}
