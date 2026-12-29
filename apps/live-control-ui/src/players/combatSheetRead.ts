import {getNativeGraphAccessGeneration} from "../api/liveTransport";

// Only for saved sheet and inventory reads in Players and Combat. A short outage
// can consume an immediate second attempt before the connection recovers.
export async function combatSheetRead<T>(
  read:()=>Promise<T>, current:()=>boolean, reconnecting?:()=>void,
):Promise<T>{
  const generation=getNativeGraphAccessGeneration();
  const delays=[500,2500,8000];
  for(let attempt=0;;attempt++){
    try{
      return await read();
    }catch(error){
      const delay=delays[attempt];
      if(!(error instanceof TypeError)||delay===undefined||!current())throw error;
      if(generation!==getNativeGraphAccessGeneration())throw error;
      reconnecting?.();
      await new Promise(resolve=>setTimeout(resolve,delay));
      if(!current()||generation!==getNativeGraphAccessGeneration())throw error;
    }
  }
}
