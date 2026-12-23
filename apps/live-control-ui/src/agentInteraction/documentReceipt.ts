// Never pass content into the editor. A matching receipt only requests a
// guarded snapshot read from the mounted Build owner.
type Notice = {world:string; documentId:string; turn:string; undone:boolean};
const notices = new EventTarget();

export function observeDocumentReceipt(detail:Notice) {
  notices.dispatchEvent(new CustomEvent("change",{detail}));
}

export function watchDocumentReceipts(world:string, documentId:string, refresh:(world:string,id:string)=>void) {
  const seen = new Map<string,boolean>();
  function changed(event:Event) {
    const receipt = (event as CustomEvent<Notice>).detail;
    if (receipt.world !== world || receipt.documentId !== documentId) return;
    const previous = seen.get(receipt.turn);
    if (previous === true || previous === receipt.undone) return;
    seen.set(receipt.turn,receipt.undone);
    refresh(world,documentId);
  }
  notices.addEventListener("change",changed);
  return () => notices.removeEventListener("change",changed);
}
