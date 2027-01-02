import type {Chapter} from "./graphPaths";

// A citation qualifies navigation only. It cannot establish a single fight.
export function battleBridge(a:Chapter,b:Chapter){
  if(a.campaign!==b.campaign || b.session!==a.session+1)return;
  const first=b.segments.slice(0,3).find(g=>g.activity==="combat");
  if(!first)return;
  const cited=new Set(b.links.filter(l=>l.now.some(id=>first.members.includes(id))).flatMap(l=>l.earlier));
  const last=a.segments.filter(g=>g.activity==="combat").at(-1);
  if(last?.members.some(id=>cited.has(id))){
    return {from:last,to:first,back:last.members.at(-1),continuation:true};
  }
  // Only look across the break itself. Another scene can follow a closing
  // action, but a later battle after intervening opening scenes is ambiguous.
  if(first!==b.segments[0])return;
  for(const group of a.segments.slice(-2).reverse()){
    if(group===last)return;
    const back=group.members.filter(id=>group.actions.includes(id)&&cited.has(id)).at(-1);
    if(back)return {from:group,to:first,back,continuation:false};
  }
}
