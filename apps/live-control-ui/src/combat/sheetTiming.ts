// Local, opt-in timing only. No names, content, telemetry or saved settings.
// Use the DOM event clock so automation and network round trips do not
// inflate a prepared switch. The task after rAF estimates a paint opportunity.
export function timeSheet(reader:HTMLElement,start:number,report:HTMLElement){
  let frame=0,task=0,first="",changes=0;
  const observer=new MutationObserver(schedule);
  const elapsed=()=>Math.round(performance.now()-start);
  let painted=0;
  function measure(){
    frame=0;
    if(!reader.querySelector(".pc-paper,.statblock-renderer,.summon-lines,.combat-corpus-paper")){
      if(reader.querySelector('[role="alert"]')){
        stop();
        report.textContent="Sheet unavailable";
      }
      return;
    }
    const headings=Array.from(reader.querySelectorAll("summary,button")).filter(el=>el.getClientRects().length);
    const state=JSON.stringify([reader.innerText,headings.map(el=>{
      const rect=el.getBoundingClientRect();
      return [rect.x,rect.y,rect.width,rect.height,el.matches(":disabled")];
    })]);
    if(first===state)return;
    if(first)changes++;
    first=state;
    if(!painted&&!task)task=window.setTimeout(()=>{
      painted=elapsed();
      update();
    },0);
    else if(painted)update();
  }
  function update(){
    report.textContent=painted+" ms · "+changes+" later changes";
  }
  function schedule(){if(!frame)frame=requestAnimationFrame(measure);}
  report.textContent="Measuring sheet";
  observer.observe(reader,{childList:true,subtree:true,characterData:true,attributes:true});
  schedule();
  function stop(){
    if(report.textContent==="Measuring sheet")report.textContent="Measurement interrupted";
    observer.disconnect();
    cancelAnimationFrame(frame);
    clearTimeout(task);
    for(const event of ["pointerdown","keydown","wheel"])window.removeEventListener(event,stop,true);
  }
  for(const event of ["pointerdown","keydown","wheel"])window.addEventListener(event,stop,true);
  return stop;
}
