import { Extension, markInputRule } from "@tiptap/core";

import { webSourceHref } from "../markdown/webSourceHref";

export const MarkdownLinkTyping = Extension.create({
  name: "markdownLinkTyping",
  addInputRules() {
    const link = this.editor.schema.marks.link;
    if (!link) return [];

    return [markInputRule({
      // Tiptap expects the final capture to be the label kept in the document.
      find: /(?<![!\\])(?=\[[^\[\]\r\n]+\]\((?<href>https?:\/\/[^\s()]+)\)$)\[([^\[\]\r\n]+)\]\(https?:\/\/[^\s()]+\)$/i,
      type: link,
      getAttributes: match => {
        const href = webSourceHref(match.groups?.href);
        return href ? { href } : false;
      },
    })];
  },
});
