import type { NativeGraph } from "./nativeGraphDemoApi";

type Role = readonly [string, "actor" | "target" | "reporter" | "audience" | "about", number];
export interface Claim {
  id: string;
  kind: "event" | "reference" | "link";
  standing: string | null;
  modality: string | null;
  predicate: string | null;
  uncertainty: string | null;
  category: string | null;
  session: number | null;
  roles: Role[];
  reviewed_facets?: [string, "character" | "place" | "collective" | "creature"][];
  subject_facet?: [string, "character" | "location" | "organization" | "faction" | "item"];
  reviewed?: [string, "later_title" | "member_of", string][];
  semantic?: {
    rule: string;
    edges: [string, string, string][];
    facets: [string, "item"][];
  };
}
export type PathNames = {nodes: ReadonlyArray<{id: string; name: string}>};

export interface Paths { narrative?: Narrative; partial_facets?: boolean; claims: Claim[]; groups: string[][]; related: [string, string][] }

const categories = new Map([
  ["person","character"],["character","character"],["place","location"],["location","location"],
  ["organization","organization"],["faction","faction"],["magic item","item"],["cursed item","item"],["item","item"],
]);

function validReading(c: Claim) {
  if (c.reviewed_facets !== undefined) {
    const seen = new Set<string>();
    if (!Array.isArray(c.reviewed_facets)) return false;
    for (const pair of c.reviewed_facets) {
      if (!Array.isArray(pair) || pair.length !== 2 || seen.has(pair[0])
        || !c.roles.some(([id])=>id===pair[0])
        || !["character","place","collective","creature"].includes(pair[1])) return false;
      seen.add(pair[0]);
    }
  }
  const subject = c.subject_facet;
  if (subject !== undefined && (c.kind !== "reference" || !Array.isArray(subject)
    || subject.length !== 2 || typeof subject[1] !== "string" || categories.get(c.category ?? "") !== subject[1]
    || !c.roles.some(([id,role,index])=>id===subject[0] && role==="about" && index===0))) return false;
  if (c.reviewed !== undefined && (!Array.isArray(c.reviewed) || !c.reviewed.every(row =>
    Array.isArray(row) && row.length===3 && row.every(part=>typeof part==="string" && part.trim())
    && row[0]!==row[2] && ["later_title","member_of"].includes(row[1])))) return false;
  if (c.semantic === undefined) return true;
  const reading = c.semantic;
  if (!reading || typeof reading.rule !== "string"
      || !Array.isArray(reading.edges) || !Array.isArray(reading.facets)) return false;
  const {rule, edges, facets} = reading;
  const roles = new Map(c.roles.map(([id,field]) => [id,field]));
  if (!edges.length) return !facets.length;
  if (c.kind === "reference" && rule === "explicit_opening_clause") {
    return !facets.length && edges.every(edge => Array.isArray(edge) && edge.length === 3
      && roles.get(edge[0]) === "about" && roles.get(edge[2]) === "about" && edge[0] !== edge[2]
      && ["owns","operates","located in","leads"].includes(edge[1]));
  }
  const [edge] = edges, [facet] = facets;
  return c.kind === "event" && rule === "completed_making" && c.modality === "completed"
    && (c.standing === "observed" || c.standing === "reported") && c.uncertainty === "?"
    && edges.length === 1 && Array.isArray(edge) && edge.length === 3
    && roles.get(edge[0]) === "actor" && edge[1] === c.predicate && roles.get(edge[2]) === "target"
    && facets.length === 1 && Array.isArray(facet) && facet.length === 2
    && facet[0] === edge[2] && facet[1] === "item";
}

export function validatePaths(value: Record<string, unknown>, graph: NativeGraph): Paths | null {
  const { claims, groups, related } = value;
  if (!Array.isArray(claims) || !Array.isArray(groups) || !Array.isArray(related)) return null;
  const nodes = new Set(graph.nodes.map(n => n.id));
  const pairs = new Map<string, Set<string>>();
  for (const e of graph.edges) {
    if (!pairs.has(e.source_id)) pairs.set(e.source_id, new Set());
    pairs.get(e.source_id)!.add(e.target_id);
  }
  return checkPaths(value, nodes, pairs);
}

// Direct sessions have no editable display. The owner endpoint verifies role edges
// against admitted facts. Require an exact label set for every visible ID.
export function validateSessionPaths(value: Record<string, unknown>, labels: Map<string,string>, preview=false) {
  const paths=checkPaths(value, new Set(labels.keys()));
  if (!paths || (!preview && !paths.narrative) || (preview && (
    !paths.claims.length || paths.claims.length>96 || paths.groups.length || paths.related.length || paths.narrative
  )) || labels.size!==paths.claims.reduce((n,c)=>n+1+c.roles.length,0)) return null;
  return paths;
}

function checkPaths(value:Record<string,unknown>, nodes:Set<string>, pairs?:Map<string,Set<string>>): Paths|null {
  const {claims,groups,related}=value;
  if(!Array.isArray(claims)||!Array.isArray(groups)||!Array.isArray(related))return null;
  const seen = new Set<string>(), participants = new Set<string>(), grouped = new Set<string>();
  for (const c of claims) {
    if (!c || !nodes.has(c.id) || seen.has(c.id) || participants.has(c.id)
      || !["event", "link", "reference"].includes(c.kind)
      || ![c.predicate, c.category, c.standing, c.modality, c.uncertainty].every(x => x === null || typeof x === "string")
      || !(c.session === null || Number.isSafeInteger(c.session))
      || !Array.isArray(c.roles) || !c.roles.length) return null;
    seen.add(c.id);
    for (const role of c.roles) {
      if (!Array.isArray(role) || role.length !== 3) return null;
      const [id, kind, index] = role;
      if (seen.has(id) || participants.has(id) || !nodes.has(id) || (pairs && !pairs.get(c.id)?.has(id))
        || !Number.isSafeInteger(index) || index < 0
        || !(c.kind === "reference" ? kind === "about" : ["actor", "target", "reporter", "audience"].includes(kind))) return null;
      participants.add(id);
    }
    if (!validReading(c)) return null;
  }
  for (const group of groups) {
    if (!Array.isArray(group) || group.length < 2) return null;
    for (const id of group) {
      if (grouped.has(id) || !participants.has(id)) return null;
      grouped.add(id);
    }
  }
  if (!related.every(pair => Array.isArray(pair) && pair.length === 2 && pair.every(id => participants.has(id)))) return null;
  return { claims, groups, related, ...(validNarrative(value.narrative,claims)?{narrative:value.narrative}:{}), ...(value.partial_facets===true ? {partial_facets:true} : {}) };
}

export interface Segment {
  editKey?:string;
  id:string; members:string[]; activity:string; activities:string[];
  actions:string[]; highlights:string[]; reason:string;
}
export interface Chapter {
  series?:{id:string;label:string;children:string[]}[];
  campaign:string; session:number; source:string; segments:Segment[];
  positions: Record<string,{index:number;line:number|null;scene:string;order:string;development?:"unresolved"|"resolves"|"revises"|"modality"|"wording"}>;
  links:{id:string;now:string[];earlier:string[]}[];
}
export interface Narrative {sessions:Chapter[]; unplaced:number}

const strings=(v:unknown):v is string[]=>Array.isArray(v) && v.every(t=>typeof t==="string");
export function validNarrative(raw:unknown,claims:Claim[]):raw is Narrative {
  const data=raw as Narrative;
  if (!data || !Array.isArray(data.sessions) || !Number.isSafeInteger(data.unplaced) || data.unplaced<0) return false;
  const byId=new Map(claims.map(c=>[c.id,c]));
  const owners=new Map<string,Chapter>();
  const groups=new Set<string>();
  for (const s of data.sessions) {
    if (!s || !s.campaign || typeof s.campaign!=="string" || typeof s.source!=="string"
      || !Number.isSafeInteger(s.session) || !s.positions || !Array.isArray(s.segments) || !Array.isArray(s.links)) return false;
    const take=(id:string,kind:string)=>{
      const p=Object.hasOwn(s.positions,id) && s.positions[id];
      const c=byId.get(id);
      if (!p || !c || c.kind!==kind || c.session!==s.session || owners.has(id)
        || (p.development!==undefined && (kind!=="event" || !["unresolved","resolves","revises","modality","wording"].includes(p.development)))
        || !Number.isSafeInteger(p.index) || typeof p.scene!=="string" || typeof p.order!=="string"
        || !(p.line===null || Number.isSafeInteger(p.line))) return false;
      owners.set(id,s);
      return true;
    };
    for (const g of s.segments) {
      if (!g || (g.editKey!==undefined && (typeof g.editKey!=="string"||!/^[a-f0-9]{64}$/.test(g.editKey))) || typeof g.id!=="string" || groups.has(g.id) || typeof g.activity!=="string"
        || typeof g.reason!=="string" || !strings(g.activities) || !strings(g.members) || !g.members.length
        || !g.members.every(id=>take(id,"event")) || !strings(g.actions) || !strings(g.highlights)) return false;
      groups.add(g.id);
      const present=new Set(g.members);
      if (![...g.actions,...g.highlights].every(id=>present.has(id))) return false;
    }
    if(s.series!==undefined){
      if(!Array.isArray(s.series))return false;
      let next=0;
      for(const parent of s.series){
        if(!parent || typeof parent.label!=="string" || !parent.label.trim() ||
          typeof parent.id!=="string" || !parent.id || groups.has(parent.id) ||
          !strings(parent.children) || parent.children.length<3)return false;
        groups.add(parent.id);
        while(next<s.segments.length && s.segments[next].id!==parent.children[0])next++;
        for(const child of parent.children)if(s.segments[next++]?.id!==child)return false;
      }
    }
    for (const l of s.links) if (!l || !take(l.id,"link") || !strings(l.now) || !strings(l.earlier)) return false;
    if (Object.keys(s.positions).some(k=>owners.get(k)!==s)) return false;
  }
  for (const s of data.sessions) for (const l of s.links) {
    if (l.now.some(id=>owners.get(id)!==s || byId.get(id)?.kind!=="event")) return false;
    for (const id of l.earlier) {
      const other=owners.get(id);
      if (!other || other.campaign!==s.campaign || other.session>=s.session || byId.get(id)?.kind!=="event") return false;
    }
  }
  return owners.size+data.unplaced===claims.filter(c=>c.kind!=="reference").length;
}
