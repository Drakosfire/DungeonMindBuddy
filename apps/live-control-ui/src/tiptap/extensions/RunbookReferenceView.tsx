import { NodeViewWrapper } from "@tiptap/react";
import type { NodeViewProps } from "@tiptap/react";
import { useContext } from "react";
import { EditablePlanCitationContext } from "../../markdownReader/EditablePlanCitationContext";

import {
  GraphNodeHoverToken,
  presentationForNodeId,
  useGraphNodeChipRuntime,
} from "../../graphReference";
import {
  GRAPH_NODE_REF_TYPE,
  isSupportedRunbookReference,
  normalizeRunbookReferenceAttrs,
  parseSavedTextCitationId,
  runbookReferenceClasses,
  type RunbookReferenceAttrs,
} from "../references/runbookReferences";

/**
 * TipTap NodeView for Plan runbook references.
 * Graph-native chips get the shared CSS hover glance; corpus chips stay md-ref spans.
 */
export function RunbookReferenceView({ node, editor }: NodeViewProps) {
  // In-memory attrs are semantic after versioned load migration.
  const attrs = normalizeRunbookReferenceAttrs(node.attrs as Partial<RunbookReferenceAttrs>, {
    labelSource: "semantic",
  });
  const { nodeViews, activeNodeId, onSelectNode, onSelectEditorNode } = useGraphNodeChipRuntime();
  const openCitation = useContext(EditablePlanCitationContext);
  const supported = isSupportedRunbookReference(attrs);
  const isGraphNode = supported && attrs.refType === GRAPH_NODE_REF_TYPE;

  if (isGraphNode) {
    const presentation = presentationForNodeId(nodeViews, attrs.refId, attrs.label);
    return (
      <NodeViewWrapper as="span" className="runbook-reference-view">
        <GraphNodeHoverToken
          presentation={presentation}
          label={attrs.label || attrs.refId}
          pinned={activeNodeId === attrs.refId}
          onSelect={() => onSelectEditorNode ? onSelectEditorNode(attrs.refId, editor) : onSelectNode(attrs.refId)}
          tokenClassName={runbookReferenceClasses(attrs)}
          buttonProps={{
            "data-md-ref-kind": attrs.kind,
            "data-md-ref-type": attrs.refType,
            "data-md-ref-id": attrs.refId,
          }}
        />
      </NodeViewWrapper>
    );
  }

  if (openCitation && supported && attrs.kind === "ref" && attrs.refType === "citation" && parseSavedTextCitationId(attrs.refId)) {
    return <NodeViewWrapper as="span" className="runbook-reference-view">
      <button type="button" className={runbookReferenceClasses(attrs)} contentEditable={false}
        data-md-ref-kind={attrs.kind} data-md-ref-type={attrs.refType} data-md-ref-id={attrs.refId}
        onClick={event => openCitation({ refId: attrs.refId, label: attrs.label, trigger: event.currentTarget })}>
        {attrs.label}
      </button>
    </NodeViewWrapper>;
  }

  const className = supported ? runbookReferenceClasses(attrs) : "md-ref-invalid";
  return (
    <NodeViewWrapper as="span" className="runbook-reference-view">
      <span
        className={className}
        data-md-ref-kind={supported ? attrs.kind : "invalid"}
        data-md-ref-type={attrs.refType}
        data-md-ref-id={attrs.refId}
        contentEditable={false}
        title={supported ? undefined : "Invalid runbook reference"}
      >
        {attrs.label}
      </span>
    </NodeViewWrapper>
  );
}
