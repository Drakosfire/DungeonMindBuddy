import { Node } from "@tiptap/core";
import { starterIllustrationMarkdown } from "../../media/mediaReferences";
import millAtDusk from "../../home/mill-at-dusk.webp";
import "./StarterIllustration.css";

export const StarterIllustration = Node.create({
  name: "starterIllustration",
  group: "inline",
  inline: true,
  atom: true,
  draggable: true,

  addAttributes() {
    return { alt: { default: "", rendered: false } };
  },

  parseHTML() {
    return [{
      tag: 'img[data-dmb-illustration="mill-at-dusk"]',
      getAttrs: element => {
        const alt = element.getAttribute("alt");
        return starterIllustrationMarkdown(alt) ? { alt } : false;
      },
    }];
  },

  renderHTML({ node }) {
    return ["img", {
      "data-dmb-illustration": "mill-at-dusk",
      class: "document-starter-illustration",
      src: millAtDusk,
      alt: node.attrs.alt,
    }];
  },
});
