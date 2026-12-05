import { parseMarkdownAst } from '../../tiptap/markdown/parseMarkdownAst';
import { getCommittedPageSnapshot } from '../../api/liveApi';
import { stripLeadingYamlFrontmatter } from '../../tiptap/markdown/stripLeadingYamlFrontmatter';
import { extractPlainTextFromPhrasing } from '../../markdownReader/markdownReaderHeadingId';

export function savedSourceSections(markdown: string, title: string) {
  const body = stripLeadingYamlFrontmatter(markdown).markdown;
  const headings = parseMarkdownAst(body).children.flatMap(node =>
    node.type === 'heading' && node.position?.start.offset != null
      ? [{title: extractPlainTextFromPhrasing(node.children), offset: node.position.start.offset}]
      : []);
  if (headings[0]?.offset !== 0 && body.slice(0, headings[0]?.offset).trim()) {
    headings.unshift({title, offset: 0});
  }
  return headings.map((section, index) => ({
    title: section.title || title,
    content: body.slice(section.offset, headings[index + 1]?.offset).trimEnd(),
  }));
}

/** Display context for repeated titles without changing passage identity or text. */
export function savedSourceSectionLabels(sections: readonly {title: string}[]): string[] {
  const counts = new Map<string, number>();
  for (const {title} of sections) counts.set(title, (counts.get(title) ?? 0) + 1);

  const used = new Set([...counts].filter(([, count]) => count === 1).map(([title]) => title));
  return sections.map(({title}, index) => {
    if (counts.get(title) === 1) return title;
    const context = sections[index - 1]?.title;
    const base = context ? `${title} (after ${context})` : `${title} (at start)`;
    let label = base;
    for (let occurrence = 2; used.has(label); occurrence++) label = `${base} · ${occurrence}`;
    used.add(label);
    return label;
  });
}

export async function readSavedSourcePage(worldId: string, documentId: string) {
  const {record, committed_markdown, committed_content_sha256} = await getCommittedPageSnapshot(documentId);
  if (record.kind !== 'worldbuilding_source' || record.world_id !== worldId ||
    record.document_id !== documentId || record.status !== 'active') {
    throw new Error('This source is unavailable in the selected World.');
  }
  if (typeof committed_markdown !== 'string' || !committed_content_sha256 || !/^[a-f0-9]{64}$/.test(committed_content_sha256)) {
    throw new Error('This source has no saved text.');
  }
  return {documentId, title: record.title, markdown: committed_markdown, sha256: committed_content_sha256};
}
