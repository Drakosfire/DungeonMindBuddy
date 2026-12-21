// RulesIngestion #61, mechanical_definitions.spell_index. Keep the generated
// artifact lazy and pin the whole export (including editions and locators).
const digest = '9a9671549d305200c91b29d204c1d6d4ef847acccf9d20f63926a546f0c5ec34';
async function hash(value:string){
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
}
type Index={
  spells:{name:string;page:number;locator:string;text:string}[];
  anchors:Record<string,{page:number;level:number}>;
  pdf:string;attribution:string;changes:string;
};
async function load(){
  const {default:raw}=await import('./index.json?raw');
  if(await hash(raw)!==digest)throw Error('Unexpected source revision');
  return JSON.parse(raw) as Index;
}
let cache:Promise<Index>|undefined;
export type Spell={name:string;source?:string|null;context?:string;facts?:string;rules?:string|null;ambiguous?:boolean};
const key=(name:string)=>name.trim().toLowerCase().replace(/’/g,"'");
export async function reference(spell:Spell){
  const index=await (cache??=load());
  const title=key(spell.name.replace(/\s*\[R\]\s*$/i,''));
  const phb=index.anchors[await hash(title)];
  const srd=index.spells.find(s=>key(s.name)===title);
  const source=spell.source?.trim();
  const exact=!spell.ambiguous && source && (
    phb && source==='PHB-2024 '+phb.page ? 'PHB 2024 · p. '+phb.page+' · Level '+phb.level :
    srd && ['SRD 5.2.1','SRD 5.2.1 '+srd.page,'SRD 5.2.1 p. '+srd.page].includes(source) ? 'SRD 5.2.1 · p. '+srd.page : undefined);
  const status=exact || (spell.ambiguous?'Conflicting sheet fields':
    source?'Citation unverified':phb&&srd?'Multiple editions · source missing':'Source missing');
  return {status,related:!exact&&phb?'Possible match · PHB 2024 p. '+phb.page:null,
    excerpt:srd&&{...srd,primary:!!exact&&exact.startsWith('SRD'),url:index.pdf+'#page='+srd.page,
      credit:index.changes+' '+index.attribution}};
}
