import {useLayoutEffect, useRef} from 'react';
/** Inert source presentation shared by direct lookup and accepted historical citations. */
export function RulesPassageView({ focusHeading, section, title, page, text, attribution, sourceUri, corpus, textSha256, onClose, excerpt = false, excerptIdentity }: {
  focusHeading?: boolean; section: string; title: string; page: string; text: string; attribution: string;
  sourceUri: string; corpus: string; textSha256: string; onClose: () => void; excerpt?: boolean;
  excerptIdentity?: { start: number; end: number; fullTextSha256: string };
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useLayoutEffect(() => { if (focusHeading) heading.current?.focus(); }, [focusHeading]);
  return <section aria-label="Cited rules passage"><h3 ref={heading} tabIndex={focusHeading ? -1 : undefined}>{section}</h3>
    <p>{title} · {page}</p>
    {excerpt && <p>Exact cited excerpt saved with this answer.</p>}
    <p style={{ whiteSpace: 'pre-wrap' }}>{text}</p><p>{attribution}</p>
    <details><summary>Source identity</summary><p>Source: {sourceUri}</p><p>Corpus: {corpus}</p>{excerptIdentity ? <><p>Codepoint range: {excerptIdentity.start}–{excerptIdentity.end} (end exclusive)</p>
      <p>Cited excerpt only; full-unit coverage is unknown.</p><p>Full unit SHA-256: {excerptIdentity.fullTextSha256}</p>
      <p>Excerpt SHA-256: {textSha256}</p></> : <p>Passage SHA-256: {textSha256}</p>}</details>
    <button type="button" onClick={onClose}>Close cited passage</button>
  </section>;
}
