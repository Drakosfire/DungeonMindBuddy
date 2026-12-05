import { splitLeadingYamlFrontmatter } from '../tiptap/markdown/stripLeadingYamlFrontmatter';

const key = 'dmb_scene_ideas';
const line = /^dmb_scene_ideas:[ \t]*(.*)\r?$/gm;

export function readSceneIdeas(markdown: string): string[] {
  const {frontmatter} = splitLeadingYamlFrontmatter(markdown);
  const matches = [...frontmatter.matchAll(line)];
  if (!matches.length) return [];
  let ideas: unknown;
  if (matches.length === 1) {
    try { ideas = JSON.parse(matches[0][1]); } catch { /* Invalid data stays untouched. */ }
  }
  if (!Array.isArray(ideas) || ideas.some(title => typeof title !== 'string' || !title.trim() || title.length > 120)
    || new Set(ideas).size !== ideas.length) throw new Error('This Plan contains unreadable scene ideas.');
  return ideas;
}

export function writeSceneIdeas(markdown: string, ideas: string[]) {
  readSceneIdeas(markdown);
  const {frontmatter, markdown: body} = splitLeadingYamlFrontmatter(markdown);
  const eol = (frontmatter || markdown).includes('\r\n') ? '\r\n' : '\n';
  const existing = [...frontmatter.matchAll(line)][0];
  const entry = `${key}: ${JSON.stringify(ideas)}`;
  let nextFrontmatter: string;
  if (!frontmatter) nextFrontmatter = `---${eol}${entry}${eol}---${eol}`;
  else if (existing) {
    const start = existing.index!;
    const end = start + existing[0].trimEnd().length;
    nextFrontmatter = frontmatter.slice(0, start) + entry + frontmatter.slice(end);
  } else {
    const start = frontmatter.indexOf('\n') + 1;
    nextFrontmatter = frontmatter.slice(0, start) + entry + eol + frontmatter.slice(start);
  }
  return nextFrontmatter + body;
}
