import { Editor } from "@tiptap/core";
import StarterKit from "@tiptap/starter-kit";
import { afterEach, expect, it } from "vitest";

import { MarkdownLinkTyping } from "./MarkdownLinkTyping";
import { WebSourceLink } from "./WebSourceLink";

let editor: Editor | undefined;
afterEach(() => editor?.destroy());

function typeMarkdown(text: string) {
  editor = new Editor({
    element: document.createElement("div"),
    extensions: [StarterKit, WebSourceLink, MarkdownLinkTyping],
  });
  for (const character of text) {
    const { view } = editor;
    const { from, to } = view.state.selection;
    const handled = view.someProp("handleTextInput", handler =>
      handler(view, from, to, character, () => view.state.tr.insertText(character, from, to)),
    );
    if (!handled) view.dispatch(view.state.tr.insertText(character, from, to));
  }
  return editor.getHTML();
}

it.each([
  ["## Arrival", "<h2>Arrival</h2>"],
  ["**Watch**", "<p><strong>Watch</strong></p>"],
  ["- Lantern", "<ul><li><p>Lantern</p></li></ul>"],
])("formats typed Markdown %s with the existing editor rules", (input, html) => {
  expect(typeMarkdown(input)).toBe(html);
});

it("converts a typed HTTPS link and preserves neighboring text", () => {
  expect(typeMarkdown("Read [the notes](https://example.com/notes) next."))
    .toContain('Read <a href="https://example.com/notes"');
  expect(editor?.getText()).toBe("Read the notes next.");
});

it.each([
  "[unsafe](javascript:alert%281%29)",
  "[unsafe](https://name:secret@example.com/)",
  "![image](https://example.com/image.png)",
  "\\[escaped](https://example.com/)",
])("leaves unsupported or unsafe link syntax literal", input => {
  expect(typeMarkdown(input)).not.toContain("<a ");
  expect(editor?.getText()).toBe(input);
});
