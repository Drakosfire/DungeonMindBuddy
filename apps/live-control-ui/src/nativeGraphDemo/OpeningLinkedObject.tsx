import { useEffect, useState, type Ref } from "react";
import type { NativeGraphEntity } from "../api/nativeGraphInspection";
import { GraphNodeViewer } from "../graphLens/GraphNodeViewer";
import { NodeDossier } from "../graphLens/NodeDossier";
import { buildNodeExplorer } from "../graphLens/nodeExplorerModel";
import { markGraphStartup } from "./graphStartupTiming";
import type { NativeGraphDemoApi } from "./nativeGraphDemoApi";

export function useOpeningLinkedObject(link: string, nodeId: string | null, api: NativeGraphDemoApi) {
  const [result, setResult] = useState<{ link: string; nodeId: string; api: NativeGraphDemoApi; detail: NativeGraphEntity }>();
  useEffect(() => {
    setResult(undefined);
    const read = api.inspectCurrentNode;
    if (!nodeId || !read) return;
    const controller = new AbortController();
    void read(nodeId, controller.signal).then(detail => {
      if (!controller.signal.aborted) setResult({ link, nodeId, api, detail });
    }).catch(() => {
      // The full Graph still owns failures and retry. This read only helps while it opens.
    });
    return () => controller.abort();
  }, [api, link, nodeId]);
  return result?.link === link && result.nodeId === nodeId && result.api === api ? result : undefined;
}

export function OpeningLinkedObject({ nodeId, detail, previewRef }: {
  nodeId: string; detail: NativeGraphEntity; previewRef: Ref<HTMLDivElement>;
}) {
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
  return <div className="native-demo-linked-preview" ref={previewRef} data-linked-node-id={nodeId}>
    <GraphNodeViewer label={label}>
      <NodeDossier model={model} detail={detail} entityId={nodeId} labels={labels} showStatblocks={false} compactPreview />
    </GraphNodeViewer>
  </div>;
}
