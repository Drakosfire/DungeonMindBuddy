// RulesIngestion #62, mechanical_definitions.spell_index. Keep the generated
// artifact lazy and pin the whole export (including editions and locators).
const digest = '6886e124325e3769e1070b0c417bc69568b107d829c92b5332e8b97a2484db07';
async function hash(value:string){
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
}
type Index={
  spells:{name:string;page:number;locator:string;text:string}[];
  anchors:Record<string,{page:number;level:number;endPage?:number;description?:string;grants?:Record<string,string>;grantPage?:number}>;
  pdf:string;attribution:string;changes:string;
};
async function load(){
  const {default:raw}=await import('./index.json?raw');
  if(await hash(raw)!==digest)throw Error('Unexpected source revision');
  return JSON.parse(raw) as Index;
}
let cache:Promise<Index>|undefined;
function verifiedIndex(){
  return cache??=load().catch(error=>{cache=undefined;throw error;});
}
export function preloadSpellReference(){
  return verifiedIndex().catch(()=>{/* Opening the citation can retry. */});
}
export type Spell={name:string;source?:string|null;context?:string;facts?:string;rules?:string|null;ambiguous?:boolean};
const key=(name:string)=>name.trim().toLowerCase().replace(/’/g,"'");
export async function reference(spell:Spell){
  const index=await verifiedIndex();
  const title=key(spell.name.replace(/\s*\[R\]\s*$/i,''));
  const phb=index.anchors[await hash(title)];
  const srd=index.spells.find(s=>key(s.name)===title);
  const source=spell.source?.trim();
  const exact=!spell.ambiguous && source && (
    phb && source==='PHB-2024 '+phb.page ? 'PHB 2024 · '+(phb.endPage?'pp. '+phb.page+'–'+phb.endPage:'p. '+phb.page)+' · Level '+phb.level :
    srd && ['SRD 5.2.1','SRD 5.2.1 '+srd.page,'SRD 5.2.1 p. '+srd.page].includes(source) ? 'SRD 5.2.1 · p. '+srd.page : undefined);
  const status=exact || (spell.ambiguous?'Conflicting sheet fields':
    source?'Citation unverified':phb&&srd?'Multiple editions · source missing':'Source missing');
  const card=exact&&exact.startsWith('PHB')?phb:undefined;
  const grant=spell.context?.trim();
  const note=card?.grants&&grant&&Object.hasOwn(card.grants,grant)?card.grants[grant]:undefined;
  const body=srd?.text.split(/Duration:[^\n]*\n/)[1]?.replace(/\s+/g,' ').trim();
  // Keep the complete excerpt in the source disclosure. End short excerpts
  // on a sentence boundary when possible, and mark truncated passages.
  const lead=body?.slice(0,320);
  const stop=lead?.lastIndexOf('. ')??-1;
  const summary=body&&lead&&body.length>lead.length?
    (stop>60?lead.slice(0,stop+1):lead.slice(0,lead.lastIndexOf(' ')))+'…':body;
  return {description:card?.description,note,grantPage:note?card?.grantPage:undefined,
    summary,status,verified:!!exact,related:!exact&&phb?'Possible match · PHB 2024 p. '+phb.page:null,
    excerpt:srd&&{...srd,primary:!!exact&&exact.startsWith('SRD'),url:index.pdf+'#page='+srd.page,
      credit:index.changes+' '+index.attribution}};
}
