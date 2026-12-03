import { useState } from "react";
import type { Editor, JSONContent } from "@tiptap/core";
import { authenticatedApiFetch } from "../api/liveApi";
import exampleImage from "../home/mill-at-dusk.webp";
import { DeferredMediaImageWizard } from "../media/DeferredMediaImageWizard";
import { MEDIA_ASSET_ID } from "../media/mediaReferences";
import { CALLOUT_KINDS, calloutKindToMarkdownMarker, defaultCalloutLabel, type CalloutKind } from "../tiptap/markdown/calloutMarkdown";
import { markdownToTiptapDoc } from "../tiptap/markdown/markdownToTiptap";
import "./buildStarterExamples.css";

const clueTable = "| Clue | Where to find it |\n| --- | --- |\n| A brass key | Under the loose stair |";

const calloutExamples: Record<CalloutKind, string> = {
  "read-aloud": "The mill wheel turns, though the stream lies still.",
  "gm-note": "The miller knows where the spare key is hidden.",
  rules: "Crossing the slick beam requires a balance check.",
  warning: "The bridge gives way if two people cross at once.",
};

const decisionExample = [
  "> [!DECISION-CONSEQUENCE]",
  "> ### Decision",
  "> The party lights the lantern.",
  ">",
  "> ### Consequence",
  "> A hidden trail becomes visible.",
].join("\n");

export function BuildStarterExamples({ editor, disabled, imageAvailable }: {
  editor: Editor | null;
  disabled: boolean;
  imageAvailable: boolean;
}) {
  const [imageOpen, setImageOpen] = useState(false);
  const [insertError, setInsertError] = useState<string | null>(null);
  const canInsert = !disabled && Boolean(editor && !editor.isDestroyed);

  function insert(nodes: JSONContent[]): boolean {
    if (disabled || !editor || editor.isDestroyed || !editor.isEditable) return false;
    const { doc, selection } = editor.state;
    const endOfBlock = selection.$to.depth ? selection.$to.after(1) : selection.to;
    // Keep examples at the page level and preserve the writer's text and selection contents.
    const target = editor.isEmpty ? { from: 0, to: doc.content.size } : endOfBlock;
    return editor.chain().insertContentAt(target, [...nodes, { type: "paragraph" }])
      .focus(undefined, { scrollIntoView: false }).run();
  }

  function insertExample(markdown: string) {
    const { doc } = markdownToTiptapDoc(markdown);
    setInsertError(doc.content?.length && insert(doc.content) ? null : "Couldn’t insert this example. Try again.");
  }

  return <>
    <section className="build-starter-examples" aria-label="Add to your page">
      <div className="build-starter-examples__image">
        <img src={exampleImage} alt="Example illustration of a mill at dusk" />
        <button type="button" disabled={!canInsert || !imageAvailable} onClick={() => setImageOpen(true)}>Add image</button>
        {!imageAvailable && <p>Image Studio is unavailable here.</p>}
      </div>
      <div>
        <table aria-label="Example clue table">
          <thead><tr><th scope="col">Clue</th><th scope="col">Where to find it</th></tr></thead>
          <tbody><tr><td>A brass key</td><td>Under the loose stair</td></tr></tbody>
        </table>
        <button type="button" disabled={!canInsert} onClick={() => insertExample(clueTable)}>Insert table</button>
      </div>
      <div>
        <h2>!Blocks</h2>
        <div className="build-starter-examples__blocks">
          {CALLOUT_KINDS.map(kind => (
            <button key={kind} type="button" disabled={!canInsert}
              onClick={() => insertExample(`> [!${calloutKindToMarkdownMarker(kind)}]\n> ${calloutExamples[kind]}`)}>
              {defaultCalloutLabel(kind)}
            </button>
          ))}
          <button type="button" disabled={!canInsert} onClick={() => insertExample(decisionExample)}>Decision / Consequence</button>
        </div>
      </div>
      {insertError && <p role="alert">{insertError}</p>}
    </section>
    {imageOpen && imageAvailable && <aside className="build-media-studio">
      <DeferredMediaImageWizard selectionOnly chooseLabel="Insert image"
        onClose={() => setImageOpen(false)}
        onChoose={async (image, _result, { signal }) => {
          signal.throwIfAborted();
          if (!MEDIA_ASSET_ID.test(image.asset_id)) throw new Error("Choose a retained image in Image Studio.");
          const { response } = await authenticatedApiFetch(`/api/live/media/images/${image.asset_id}/metadata`, { signal });
          const retained = response.ok ? await response.json() : null;
          signal.throwIfAborted();
          if (retained?.asset_id !== image.asset_id || !["staged", "ready"].includes(retained.state)) {
            throw new Error("This image is unavailable. Choose another from Image Studio.");
          }
          if (!insert([{ type: "paragraph", content: [{ type: "mediaImage", attrs: { assetId: image.asset_id, alt: "Scene illustration" } }] }])) {
            throw new Error("Open an editable draft before inserting the image.");
          }
          setImageOpen(false);
        }} />
    </aside>}
  </>;
}
