import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { interceptPrimaryNavigationClick } from "../chrome/appNavigation";
import { predicatePhrase } from "../localWorld/worldGraphCanvas/edgeCaption";
import { markGraphStartup } from "./graphStartupTiming";
import type { NativeGraphDemoApi, NativeGraphRecentConnections } from "./nativeGraphDemoApi";

export function GraphRecentConnections({ api, onFocusHandoff }: {
  readonly api: NativeGraphDemoApi;
  readonly onFocusHandoff: () => void;
}) {
  const [result, setResult] = useState<{
    api: NativeGraphDemoApi;
    sample: NativeGraphRecentConnections;
  }>();
  const regionRef = useRef<HTMLElement>(null);
  const heading = useId();
  const sample = result?.api === api ? result.sample : undefined;

  useEffect(() => {
    const read = api.readRecentConnections;
    if (!read) return;
    const controller = new AbortController();
    // Avoid a competing read when the retained full canvas is about to arrive.
    const timer = window.setTimeout(() => {
      void read(controller.signal).then(value => {
        if (!controller.signal.aborted && value?.connections.length) {
          setResult({ api, sample: value });
        }
      }).catch(() => { /* The full read owns errors and retry. */ });
    }, 275);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [api]);

  useLayoutEffect(() => {
    const region = regionRef.current;
    if (!sample || !region) return;
    return () => {
      if (region.contains(document.activeElement)) onFocusHandoff();
    };
  }, [sample, onFocusHandoff]);
  useEffect(() => {
    if (sample) markGraphStartup("recent connections ready");
  }, [sample]);
  if (!sample) return null;

  const nodeHref = (node: string) => "/graph?" + new URLSearchParams({
    world: sample.scope.managed_world_id,
    node,
  });
  return <section className="native-demo-recent-connections" aria-labelledby={heading} ref={regionRef}>
    <h2 id={heading}>Recent connections</h2>
    <ul>{sample.connections.map(connection => <li key={connection.id}>
      <a href={nodeHref(connection.source.id)} onClick={interceptPrimaryNavigationClick}>{connection.source.label}</a>
      {" "}
      <span>{predicatePhrase(connection.predicate)}</span>
      {" "}
      <a href={nodeHref(connection.target.id)} onClick={interceptPrimaryNavigationClick}>{connection.target.label}</a>
    </li>)}</ul>
  </section>;
}
