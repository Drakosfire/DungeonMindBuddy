import { useEffect, useState } from "react";
import type { NativeGraphEntity } from "../api/nativeGraphInspection";
import { GraphNodeViewer } from "../graphLens/GraphNodeViewer";
import { NodeDossier } from "../graphLens/NodeDossier";
import { buildNodeExplorer } from "../graphLens/nodeExplorerModel";
import { markGraphStartup } from "./graphStartupTiming";
import type { NativeGraphDemoApi } from "./nativeGraphDemoApi";

type InspectCurrentNode = NonNullable<NativeGraphDemoApi["inspectCurrentNode"]>;

export function useOpeningLinkedObject(link: string, nodeId: string | null, read: InspectCurrentNode | undefined) {
  const [result, setResult] = useState<{ link: string; nodeId: string; read: InspectCurrentNode; detail: NativeGraphEntity }>();
  useEffect(() => {
    setResult(undefined);
    if (!nodeId || !read) return;
    const controller = new AbortController();
    void read(nodeId, controller.signal).then(detail => {
      if (!controller.signal.aborted) setResult({ link, nodeId, read, detail });
    }).catch(() => {
      // The full Graph still owns failures and retry. This read only helps while it opens.
    });
    return () => controller.abort();
  }, [link, nodeId, read]);
  return result?.link === link && result.nodeId === nodeId && result.read === read ? result : undefined;
}

export function OpeningLinkedObject({ nodeId, detail }: { nodeId: string; detail: NativeGraphEntity }) {
  const names = [...new Set(detail.entity.assertions.flatMap(assertion => (
    assertion.subject_entity_id === nodeId && assertion.predicate === "dnd5e:name"
      && assertion.value.kind === "literal" && typeof assertion.value.value === "string"
      ? [assertion.value.value] : []
  )))];
  const label = names.length === 1 ? names[0] : names.length ? "Multiple recorded names" : "Unnamed object";
  const labels = new Map([[nodeId, label]]);
  const model = buildNodeExplorer(detail, nodeId, labels);
  useEffect(() => {
    markGraphStartup("linked object ready");
  }, [detail]);
  return <GraphNodeViewer label={label}>
    <NodeDossier model={model} detail={detail} entityId={nodeId} labels={labels} showStatblocks={false} compactPreview />
  </GraphNodeViewer>;
}
