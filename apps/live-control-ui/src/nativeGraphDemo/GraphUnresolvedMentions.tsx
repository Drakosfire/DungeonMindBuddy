import { useEffect, useState } from "react";
import { interceptPrimaryNavigationClick } from "../chrome/appNavigation";
import type { NativeGraphDemoApi, UnresolvedGraphMention } from "./nativeGraphDemoApi";

// The mention endpoint counts Unicode code points. Local object search keeps the full query.
function mentionTerm(query: string) {
  const trimmed = query.trim();
  let end = 0, count = 0;
  for (const character of trimmed) {
    end += character.length;
    if (++count === 120) break;
  }
  return count < 2 ? "" : trimmed.slice(0, end);
}

export function GraphUnresolvedMentions({ query, search, buildHref }: {
  query: string;
  search: NonNullable<NativeGraphDemoApi["searchMentions"]>;
  buildHref: string;
}) {
  const [result, setResult] = useState<{
    query: string;
    search: typeof search;
    mentions?: readonly UnresolvedGraphMention[];
  }>();
  const term = mentionTerm(query);
  useEffect(() => {
    setResult(undefined);
    if (!term) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void search(term, controller.signal).then(mentions => {
        if (!controller.signal.aborted) setResult({ query: term, search, mentions });
      }, () => {
        if (!controller.signal.aborted) setResult({ query: term, search });
      });
    }, 250);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [term, search]);

  if (!term || result?.query !== term || result.search !== search) return null;
  if (!result.mentions) return <p role="status">Document mentions are unavailable.</p>;
  if (!result.mentions.length) return null;
  return <section aria-label="Unresolved document mentions">
    <h3>Unresolved document mentions</h3>
    <ul>{result.mentions.map(mention => {
      const url = new URL(buildHref, window.location.origin);
      url.searchParams.set("documentId", mention.document_id);
      return <li key={JSON.stringify([mention.document_id, mention.label])}>
        <a data-graph-search-result href={`${url.pathname}${url.search}`} onClick={interceptPrimaryNavigationClick}>
          {mention.label} <small>{mention.title}</small>
        </a>
      </li>;
    })}</ul>
  </section>;
}
