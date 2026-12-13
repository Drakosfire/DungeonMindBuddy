import { STARTER_ILLUSTRATION } from "../media/mediaReferences";
import { markdownToTiptapDoc } from "../tiptap/markdown/markdownToTiptap";

const rulesMarker = "> [!RULES]";
const rulesText = "> Crossing the slick beam requires a balance check.";

// Use the same Markdown vocabulary and nodes as a saved Build page.
const starterMarkdown = [
  "## The mill at dusk",
  "No one has lived in the old mill for years. Tonight there’s a lantern in its window.",
  `![The old mill at dusk](${STARTER_ILLUSTRATION})`,
  "> [!READ-ALOUD]\n> The mill wheel turns, though the stream lies still.",
  "| Clue | Where to find it |\n| --- | --- |\n| A brass key | Under the loose stair |\n| A trail of wax | From the lantern to the cellar |",
  [
    "> [!GM-NOTE] How to write a Rules block",
    "> Choose **Import** in the Build toolbar and enter these two consecutive lines in the Markdown field. Keep the `>` at the start of each line.",
    ">",
    `> \`${rulesMarker}\`\\`,
    `> \`${rulesText}\``,
    ">",
    "> The Rules block below shows how they render.",
  ].join("\n"),
  [rulesMarker, rulesText].join("\n"),
  "> [!WARNING]\n> The bridge gives way if two people cross at once.",
  "> [!DECISION-CONSEQUENCE]\n> ### Decision\n> The party lights the lantern.\n>\n> ### Consequence\n> A hidden trail becomes visible.",
].join("\n\n");

export const blankPage = { type: "doc", content: [{ type: "paragraph" }] };
export const millExample = () => markdownToTiptapDoc(starterMarkdown).doc;
