import {useLayoutEffect, useMemo, useRef, useState} from "react";
import {createPortal} from "react-dom";
import {parseMarkdownAst} from "../tiptap/markdown/parseMarkdownAst";
import {stripLeadingYamlFrontmatter} from "../tiptap/markdown/stripLeadingYamlFrontmatter";
import type {Finding} from "../api/documentFindings";
import {buildDocumentScrollPane} from "./buildDocumentNavigation";

// The endpoint's byte interval was verified against committed Markdown. The
// rendered editor may hide Markdown delimiters, headings or inline widgets.
// Paint only unambiguous visible text. The verified quote stays in the panel
// when the rich rendering cannot be mapped safely.
export function passageRanges(root: HTMLElement, source: string, findings: Finding[]) {
  const ranges = new Map<string, Range>();
  const body = stripLeadingYamlFrontmatter(source);
  // Match entire plain paragraphs in source order, separately for each
  // literal. A formatted paragraph rendering the same text would change
  // the multiplicity, making that group unsafe to paint.
  const paragraphs = new Map<string,number[]>();
  try {
    for (const node of parseMarkdownAst(body.markdown).children) {
      if (node.type !== "paragraph" || node.children.some(child=>child.type !== "text")) continue;
      const start = node.position?.start.offset;
      const end = node.position?.end.offset;
      if (start === undefined || end === undefined) continue;
      const value = body.markdown.slice(start,end);
      if (!paragraphs.has(value)) paragraphs.set(value,[]);
      paragraphs.get(value)!.push(body.removedLength+start);
    }
  } catch {
    return ranges;
  }
  const rendered = new Map<string,Element[]>();
  for (const element of root.matches("p") ? [root] : Array.from(root.children)) {
    if (!element.matches("p")) continue;
    const value = element.textContent ?? "";
    if (!rendered.has(value)) rendered.set(value,[]);
    rendered.get(value)!.push(element);
  }
  const pairs: {start:number; end:number; element:Element}[] = [];
  for (const [value,starts] of paragraphs) {
    const elements = rendered.get(value);
    if (elements?.length !== starts.length) continue;
    starts.forEach((start,index)=>pairs.push({start,end:start+value.length,element:elements[index]}));
  }
  const bytes = new TextEncoder().encode(source);
  const decoder = new TextDecoder("utf-8",{ignoreBOM:true});
  for (const {quote,start_byte,key} of findings) {
    if (!quote || start_byte === null) continue;
    const offset = decoder.decode(bytes.subarray(0,start_byte)).length;
    const pair = pairs.find(p=>p.start<=offset && offset+quote.length<=p.end);
    if (!pair || pair.element.closest('[contenteditable="false"],[hidden],[aria-hidden="true"]')
      || pair.element.querySelector('[contenteditable="false"],[hidden],[aria-hidden="true"],br')) continue;
    const pos = offset-pair.start;
    const end = pos+quote.length;
    const walker = document.createTreeWalker(pair.element,NodeFilter.SHOW_TEXT);
    const parts: {text:Text;start:number}[] = [];
    let cursor = 0;
    for (let text = walker.nextNode() as Text | null; text; text = walker.nextNode() as Text | null) {
      parts.push({text,start:cursor});
      cursor += text.length;
    }
    const from = parts.find(part => part.start <= pos && pos < part.start + part.text.length);
    const to = parts.find(part => part.start < end && end <= part.start + part.text.length);
    if (!from || !to) continue;
    const range = document.createRange();
    range.setStart(from.text,pos-from.start);
    range.setEnd(to.text,end-to.start);
    if (range.toString() === quote) ranges.set(key,range);
  }
  return ranges;
}

type Star = {finding: Finding; top: number};
export function RecapPassages({root, source, findings, selected, jump, onStar}: {
  root: HTMLElement; source: string; findings: Finding[]; selected?: string;
  jump: number; onStar: (finding: Finding) => void;
}) {
  const paper = root.closest<HTMLElement>(".build-surface-editor");
  const ranges = useMemo(() => passageRanges(root,source,findings), [root,source,findings]);
  const [stars,setStars] = useState<Star[]>([]);
  useLayoutEffect(() => {
    if (!paper) return;
    function place() {
      const origin = paper!.getBoundingClientRect().top;
      const locations: Star[] = [];
      for (const finding of findings) {
        const rect = ranges.get(finding.key)?.getClientRects()[0];
        if (rect) locations.push({finding,top:rect.top-origin+(rect.height-22)/2});
      }
      let last = -Infinity;
      setStars(locations.sort((a,b)=>a.top-b.top).filter(({top})=>{
        if (top-last < 22) return false;
        last = top;
        return true;
      }));
    }
    place();
    const resize = new ResizeObserver(place);
    resize.observe(root);
    return () => resize.disconnect();
  }, [paper,root,findings,ranges]);

  useLayoutEffect(() => {
    if (typeof Highlight === "undefined" || !CSS.highlights) return;
    const all = new Highlight(...ranges.values());
    CSS.highlights.set("recap-evidence",all);
    const current = selected && ranges.get(selected);
    if (current) {
      const focus = new Highlight(current);
      focus.priority = 1;
      CSS.highlights.set("recap-current",focus);
    }
    return () => {
      CSS.highlights.delete("recap-evidence");
      CSS.highlights.delete("recap-current");
    };
  },[ranges,selected]);

  // Geometry and final dispositions may change without a new navigation.
  const lastJump = useRef(jump);
  useLayoutEffect(() => {
    if (lastJump.current === jump) return;
    lastJump.current = jump;
    const reader = buildDocumentScrollPane(root);
    const range = selected && ranges.get(selected);
    if (!reader || !range || !jump) return;
    const rect = range.getBoundingClientRect();
    reader.scrollTop += rect.top-reader.getBoundingClientRect().top-reader.clientHeight/3;
  },[jump,root,selected,ranges]);
  if (!paper) return null;
  return createPortal(stars.map(({finding,top})=>
    <button key={finding.key} className="build-memory-star" style={{top}} type="button"
      data-testid="build-margin-star" aria-label={`Earlier mentions of ${finding.label}`}
      title={`Earlier mentions of ${finding.label}`} aria-pressed={selected===finding.key}
      onClick={()=>onStar(finding)}>✦</button>),paper);
}
