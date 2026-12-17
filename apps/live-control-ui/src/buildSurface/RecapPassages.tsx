import {useLayoutEffect, useMemo, useRef, useState} from "react";
import {createPortal} from "react-dom";
import type {Finding} from "../api/documentFindings";

// The endpoint's byte interval was verified against committed Markdown. The
// rendered editor may hide Markdown delimiters, headings or inline widgets.
// Paint only unambiguous visible text. The verified quote stays in the panel
// when the rich rendering cannot be mapped safely.
export function passageRanges(root: HTMLElement, source: string, findings: Finding[]) {
  const parts: {text: Text; start: number}[] = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let visible = "";
  let block: Element | null = null;
  for (let text = walker.nextNode() as Text | null; text; text = walker.nextNode() as Text | null) {
    const parent = text.parentElement;
    if (!parent || parent.closest('[contenteditable="false"],[hidden], [aria-hidden="true"]')) continue;
    const next = parent.closest("p, h1, h2, h3, h4, h5, h6, pre, li, td, th");
    if (parts.length && block !== next) visible += "\n";
    block = next;
    parts.push({text, start:visible.length});
    visible += text.data;
  }
  const ranges = new Map<string, Range>();
  // A unique literal can be a hidden link destination while the same
  // rendered word comes from formatted text elsewhere. Require agreement
  // on the whole prose and the exact UTF-8 prefix, even for unique quotes.
  if (visible.replace(/\s/g,"") !== source.replace(/\s/g,"")) return ranges;
  const bytes = new TextEncoder().encode(source);
  const byIndex: number[] = [];
  for (let i=0; i<visible.length; i++) if (!/\s/.test(visible[i])) byIndex.push(i);
  const decoder = new TextDecoder();
  for (const finding of findings) {
    const {quote, start_byte} = finding;
    if (!quote || start_byte === null) continue;
    const prefix = decoder.decode(bytes.subarray(0,start_byte)).replace(/\s/g,"");
    const pos = byIndex[prefix.length];
    if (pos === undefined || !visible.startsWith(quote,pos)) continue;
    const end = pos + quote.length;
    const from = parts.find(part => part.start <= pos && pos < part.start + part.text.length);
    const to = parts.find(part => part.start < end && end <= part.start + part.text.length);
    if (!from || !to) continue;
    const range = document.createRange();
    range.setStart(from.text,pos-from.start);
    range.setEnd(to.text,end-to.start);
    if (range.toString() === quote) ranges.set(finding.key,range);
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
    const reader = root.closest<HTMLElement>(".conversation-dock__reader");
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
