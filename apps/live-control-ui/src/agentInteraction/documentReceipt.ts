// Never pass content into the editor. A matching receipt only requests a
// guarded snapshot read from the mounted Build owner.
type Notice = {world:string; documentId:string; turn:string; undone:boolean; runRevision?:number};
function revisionHint({undone,runRevision}:Pick<Notice,"undone"|"runRevision">) {
  return !undone && typeof runRevision==="number" && Number.isSafeInteger(runRevision) && runRevision>0
    ? {runRevision} : {};
}
const notices = new EventTarget();

function channelName(world:string, documentId:string) {
  return "buddy-document-receipt:" + JSON.stringify([world,documentId]);
}

export function observeDocumentReceipt(detail:Notice) {
  notices.dispatchEvent(new CustomEvent("change",{detail}));
  // Build links open another tab. Send only an invalidation hint, even
  // when the sender has no mounted Build viewer of its own.
  try {
    const channel = new BroadcastChannel(channelName(detail.world,detail.documentId));
    try { channel.postMessage({turn:detail.turn, undone:detail.undone,...revisionHint(detail)}); }
    finally { channel.close(); }
  } catch { /* Local delivery still works without cross-tab support. */ }
}

export function watchDocumentReceipts(world:string, documentId:string, refresh:(world:string,id:string,runRevision?:number)=>void) {
  const seen = new Map<string,boolean>();
  function changed(event:Event) {
    const receipt = (event as CustomEvent<Notice>).detail;
    if (receipt.world !== world || receipt.documentId !== documentId) return;
    const previous = seen.get(receipt.turn);
    if (previous === true || previous === receipt.undone) return;
    seen.set(receipt.turn,receipt.undone);
    const {runRevision}=revisionHint(receipt);
    if (runRevision !== undefined) refresh(world,documentId,runRevision);
    else refresh(world,documentId);
  }
  let peer: BroadcastChannel | undefined;
  try {
    peer = new BroadcastChannel(channelName(world,documentId));
    peer.onmessage = ({data}) => {
      if (typeof data?.turn !== "string" || !data.turn || typeof data.undone !== "boolean") return;
      changed(new CustomEvent("change",{detail:{world,documentId,turn:data.turn,undone:data.undone,...revisionHint(data)}}));
    };
  } catch { /* The next open reads durable state. */ }
  notices.addEventListener("change",changed);
  return () => {
    notices.removeEventListener("change",changed);
    peer?.close();
  };
}

export const combatNoteKey = (encounter:string) => JSON.stringify(["combat", encounter]);

export const playFieldKey = (run:string, field:string, scene:string|null = null) =>
  JSON.stringify(["play",run,field,scene]);
