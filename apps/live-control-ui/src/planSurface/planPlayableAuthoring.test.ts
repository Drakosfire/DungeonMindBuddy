import { PlanCardEditing, setPlanCardScope } from "./planCardEditing";
import { worldContextReferences } from "../worldContext/worldContextReferences";
import { Editor } from '@tiptap/core';
import { afterEach, expect, it } from 'vitest';
import { DEFAULT_MARKDOWN_EDITOR_EXTENSIONS } from '../tiptap/MarkdownEditorCore';
import { markdownToTiptapDoc } from '../tiptap/markdown/markdownToTiptap';
import { tiptapJsonToSemanticMarkdown } from '../tiptap/markdown/calloutMarkdown';
import { indexPlayableStructureV2 } from '../tiptap/playable/playableStructureIndex';
import { deleteOutlineCard, addOutlineCard, renameOutlineItem, createAdventureBranch, addSceneContextReference, removeSceneContextReference, updatePlanContextReference, addConnectedSceneChoice, addOpeningSceneToSingleBeat, attachSavedSceneCitation, canInsertAfterSceneCue, insertSceneWorldReference, insertSavedSceneStatblock, insertPreparedRollTable, insertPlanStructure, insertSceneOnPlanPath, keepPlayedFork, planStructureActions, promotePlanHeading, prepareUnstructuredPlanForPlay, previewPlanOutline, suggestOutlineRoutes } from './planPlayableAuthoring';
let editor: Editor;
afterEach(()=>{editor?.destroy();document.body.replaceChildren();});
function mount(markdown='', cardEditing = false) {editor=new Editor({element:document.body.appendChild(document.createElement('div')),extensions:cardEditing ? [...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, PlanCardEditing] : DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,editorProps:{handleScrollToSelection:()=>true},content:markdownToTiptapDoc(markdown).doc});return editor;}
function insert(kind:'scene'|'beat') {return insertPlanStructure(editor,kind,editor.state);}
it('round-trips a connected scene choice and rejects a missing destination without mutating the draft', () => {
  mount([
    '<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->', '## Act one', '',
    '<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->', '### Arrival', '', 'Keep this cue.', '',
    '<!-- dmb-playable-element:v2 kind=scene id=scene:yard -->', '### Yard', '', 'Keep that cue.',
  ].join('\n'));
  const before = editor.getJSON();
  const outcomes = [{label: 'Take the stairs', sceneId: 'scene:yard'}, {label: 'Wait at the gate', sceneId: 'scene:arrival'}];
  expect(() => addConnectedSceneChoice(editor, editor.state, 'scene:arrival', 'How do we enter?', [
    outcomes[0], {...outcomes[1], sceneId: 'scene:missing'},
  ])).toThrow('existing scene');
  expect(editor.getJSON()).toEqual(before);
  addConnectedSceneChoice(editor, editor.state, 'scene:arrival', 'How do we enter?', outcomes);
  const markdown = tiptapJsonToSemanticMarkdown(editor.getJSON());
  expect(markdown).toContain('Keep this cue.');
  expect(markdown).toContain('Keep that cue.');
  expect(indexPlayableStructureV2(markdownToTiptapDoc(markdown).doc)).toMatchObject({status: 'ready', index: {
    choices: [{sceneId: 'scene:arrival'}], options: [{activates: ['scene:yard']}, {activates: ['scene:arrival']}],
  }});
  editor.commands.undo();
  expect(editor.getJSON()).toEqual(before);
  expect(() => addConnectedSceneChoice(editor, editor.state, 'scene:arrival', 'How do we enter?', [
    outcomes[0], {label:'Look for a guide', sceneTitle:'Find the keeper', rejoinSceneId:'scene:missing'},
  ])).toThrow('scene to rejoin');
  expect(editor.getJSON()).toEqual(before);
  addConnectedSceneChoice(editor, editor.state, 'scene:arrival', 'How do we enter?', [
    outcomes[0], {label:'Look for a guide', sceneTitle:'Find the keeper', rejoinSceneId:'scene:yard'},
  ]);
  const saved = tiptapJsonToSemanticMarkdown(editor.getJSON());
  const reopened = indexPlayableStructureV2(markdownToTiptapDoc(saved).doc);
  if (reopened.status !== 'ready') throw new Error('Expected a saved playable Plan');
  const branch = reopened.index.beats.at(-1)!;
  const branchScene = reopened.index.scenes.at(-1)!;
  expect(branch.beatKind).toBe('optional');
  expect(branchScene.beatId).toBe(branch.beatId);
  expect(reopened.index.choices).toMatchObject([{sceneId:'scene:arrival'}, {sceneId:branchScene.sceneId}]);
  expect(reopened.index.options.map(option => option.activates)).toEqual([
    ['scene:yard'], [branch.beatId], ['scene:yard'],
  ]);
  expect(saved).toContain('Find the keeper');
  editor.commands.undo();
  expect(editor.getJSON()).toEqual(before);
});

it("keeps a played fork as one optional route with its original departure and rejoin",()=>{
 mount([
  '<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->','## Act one','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->','### Arrival','','Keep this cue.','',
  '<!-- dmb-playable-element:v2 kind=choice id=choice:door -->','### Which door?','',
  '<!-- dmb-playable-element:v2 kind=option id=option:secret activates=scene:secret -->','- If the key fits','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:secret -->','### Secret room','','Keep that cue.',
 ].join('\n'));
 const suffix='a'.repeat(32);
 const fork={fork_id:`fork:${suffix}`,from_scene_id:'scene:arrival',rejoin_scene_id:'scene:secret',
   title:'Follow the runner',cue:'The runner drops a key.',visited:true};
 const original=editor.getJSON().content!;
 expect(()=>keepPlayedFork(editor,{...fork,rejoin_scene_id:'scene:missing'})).toThrow('missing from the current Plan');
 expect(editor.getJSON().content).toEqual(original);
 expect(keepPlayedFork(editor,fork)).toBe('added');
 const saved=tiptapJsonToSemanticMarkdown(editor.getJSON());
 expect(saved).toContain('Keep this cue.');
 expect(saved).toContain('Keep that cue.');
 expect(saved).toContain('The runner drops a key.');
 const index=indexPlayableStructureV2(markdownToTiptapDoc(saved).doc);
 expect(index).toMatchObject({status:'ready',index:{
   beats:[{beatId:'beat:one',beatKind:'spine'},{beatId:`beat:fork-${suffix}`,beatKind:'optional'}],
   choices:expect.arrayContaining([
     expect.objectContaining({choiceId:`choice:fork-enter-${suffix}`,sceneId:'scene:arrival',beatId:'beat:one'}),
     expect.objectContaining({choiceId:`choice:fork-exit-${suffix}`,sceneId:`scene:fork-${suffix}`,beatId:`beat:fork-${suffix}`}),
   ]),
   options:expect.arrayContaining([
     expect.objectContaining({optionId:'option:secret',activates:['scene:secret']}),
     expect.objectContaining({optionId:`option:fork-enter-${suffix}`,activates:[`beat:fork-${suffix}`]}),
     expect.objectContaining({optionId:`option:fork-exit-${suffix}`,activates:['scene:secret']}),
   ]),
 }});
 expect(keepPlayedFork(editor,fork)).toBe('already');
 expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toBe(saved);
});
it('inserts before the selected first Scene and retains the authored branch on reopen',()=>{
 const source=[
  '<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->','## Act one','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->','### Arrival','','Keep this cue.','',
  '<!-- dmb-playable-element:v2 kind=choice id=choice:door -->','### Which door?','',
  '<!-- dmb-playable-element:v2 kind=option id=option:secret activates=scene:secret -->','- If the key fits','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:secret -->','### Secret room','','Keep that cue.',
 ].join('\n');
 mount(source);
 selectHeading('Arrival');
 const before=editor.getJSON().content!;
 expect(planStructureActions(editor)).toContainEqual(expect.objectContaining({operation:'insert-before',disabledReason:null}));
 const id=insertPlanStructure(editor,'scene',editor.state,'before-scene');
 expect(editor.getJSON().content!.filter(node=>node.attrs?.playableElementId!==id)).toEqual(before);
 const reopened=markdownToTiptapDoc(tiptapJsonToSemanticMarkdown(editor.getJSON())).doc;
 expect(indexPlayableStructureV2(reopened)).toMatchObject({status:'ready',index:{
   scenes:[{sceneId:id},{sceneId:'scene:arrival'},{sceneId:'scene:secret'}],
   options:[{optionId:'option:secret',activates:['scene:secret']}],
 }});
});
it('rejects a moved Scene selection before inserting',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:one -->\n## One\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->\n### Arrival');
 selectHeading('Arrival');
 const stale=editor.state;
 selectHeading('One');
 const current=editor.getJSON();
 expect(()=>insertPlanStructure(editor,'scene',stale,'before-scene')).toThrow('cursor changed');
 expect(()=>insertPlanStructure(editor,'scene',editor.state,'before-scene')).toThrow('Scene heading');
 expect(editor.getJSON()).toEqual(current);
});
it('prepares plain one-shot notes for Play without losing or moving them',()=>{
 mount('The Lantern at Hollow Bridge\n\nHook: A ferryman asks for help.\n\nScenes: Investigate the bridge; bargain with the spirit.\n\nTwist: The lantern keeps the spirits asleep.');
 const before=editor.getJSON().content!;
 prepareUnstructuredPlanForPlay(editor,editor.state);
 const after=editor.getJSON().content!;
 expect(after.slice(2)).toEqual(before);
 const source=tiptapJsonToSemanticMarkdown(editor.getJSON());
 expect(source).toContain('kind=beat');expect(source).toContain('The lantern keeps the spirits asleep.');
 expect(indexPlayableStructureV2(editor.getJSON())).toMatchObject({status:'ready',index:{beats:[expect.objectContaining({beatKind:'spine'})]}});
 expect(indexPlayableStructureV2(editor.getJSON())).toMatchObject({status:'ready',index:{scenes:[expect.anything()]}});
 editor.commands.undo();expect(editor.getJSON().content).toEqual(before);
});
it('suggests interleaved routes and leaves the reunion optional', () => {
 expect(suggestOutlineRoutes([
   '1. Cold open — The party splits', '2. Exchange — Two leads', '3. Bath House — An empty chair',
   '4. Exchange — How far?', '5. Bath House — The room moves', '6. Let the two groups meet',
 ])).toEqual([[1, 2], [3], [4], [], [], []]);
 expect(suggestOutlineRoutes(['Arrival', 'Gate — Search', 'End'])).toEqual([[], [], []]);
});

it('converts pasted numbered labels and preserves the intervening bullet lists', () => {
 mount('**Session 31 in Edge**\n\n1. **Cold open**\n\n- Start here.\n\n2. **Bath House**\n\n- Ask the Wolf.');
 const before = editor.getJSON();
 expect(previewPlanOutline(editor.state)).toEqual(['1. Cold open', '2. Bath House']);
 prepareUnstructuredPlanForPlay(editor, editor.state, [[1], []]);
 const result = indexPlayableStructureV2(editor.getJSON());
 expect(result).toMatchObject({ status: 'ready', index: { scenes: [expect.anything(), expect.anything()] } });
 const nodes = editor.getJSON().content ?? [];
 expect(nodes.filter(node => node.type === 'paragraph')[0]).toEqual(before.content?.[0]);
 expect(nodes.filter(node => node.type === 'bulletList' && node.content?.[0].attrs?.playableElementKind !== 'option'))
   .toEqual(before.content?.filter(node => node.type === 'bulletList'));
 editor.commands.undo();
 expect(editor.getJSON()).toEqual(before);
});
it("prepares a titled outline without counting Plan context as an opening scene", () => {
  const editor = mount("# Adventure\n\n## Arrival\n\nRead the note.\n\n## Exit\n\nFollow the trail.");
  updatePlanContextReference(editor, { nodeId: "loc:edge", label: "Edge", role: "Location" }, "add");
  expect(previewPlanOutline(editor.state)).toEqual(["Arrival", "Exit"]);
  prepareUnstructuredPlanForPlay(editor, editor.state, [[1], []]);
  expect(worldContextReferences(editor.getJSON().content!.slice(0, 1)))
    .toEqual([{ nodeId: "loc:edge", label: "Edge", role: "Location", explicit: true }]);
  expect(editor.getJSON().content?.filter(node => node.attrs?.playableElementKind === "scene")).toHaveLength(2);
});

it('keeps an explicit section heading when its body has numbered questions and bullets', () => {
 mount('# Adventure\n\n## Opening\n\nAn NPC waits.\n\n1. First question\n\n- First answer.\n\n2. Second question\n\n- Second answer.');
 const original = editor.getJSON().content ?? [];
 expect(previewPlanOutline(editor.state)).toEqual(['Opening']);
 prepareUnstructuredPlanForPlay(editor, editor.state, [[]]);
 expect(editor.getJSON().content?.slice(3)).toEqual(original.slice(2));
});
it('creates independent routes from the outline without changing the original beats', () => {
 const source = '# Edge\n\n## Split\n\nBoth groups set out.\n\n## Exchange\n\n- Check the cellar.\n\n## Bath House\n\n- Ask about the empty chair.\n\n## Reunion\n\nMeet if someone calls.';
 mount(source);
 const captured = editor.state;
 const before = editor.getJSON();
 expect(() => prepareUnstructuredPlanForPlay(editor, captured, [[0], [], [], []])).toThrow('distinct destination');
 expect(editor.getJSON()).toEqual(before);
 prepareUnstructuredPlanForPlay(editor, captured, [[1, 2], [3], [3], []]);
 const result = indexPlayableStructureV2(editor.getJSON());
 if (result.status !== 'ready') throw new Error('Expected a playable outline');
 const { scenes, options } = result.index;
 expect(options.map(option => option.activates)).toEqual([[scenes[1].sceneId], [scenes[2].sceneId], [scenes[3].sceneId], [scenes[3].sceneId]]);
 expect(editor.state.doc.textContent).toContain('Check the cellar.');
 expect(editor.state.doc.textContent).toContain('Ask about the empty chair.');
 expect(() => prepareUnstructuredPlanForPlay(editor, captured)).toThrow('Plan changed');
 editor.commands.undo();
 expect(editor.getJSON()).toEqual(before);
});
it('preserves a title and makes existing section headings playable',()=>{
 mount('# Adventure\n\nAn opening note.\n\n## The bridge\n\nA ferryman waits.\n\n## The marsh\n\nA spirit appears.');
 const before=editor.getJSON().content!;
 prepareUnstructuredPlanForPlay(editor,editor.state);
 const after=editor.getJSON().content!;
 expect(after[0]).toEqual(before[0]);
 expect(after[3]).toEqual(before[1]);
 expect(after[4].content).toEqual(before[2].content);
 expect(after[7].content).toEqual(before[4].content);
 expect(indexPlayableStructureV2(editor.getJSON())).toMatchObject({status:'ready',index:{beats:[expect.anything(),expect.anything(),expect.anything()]}});
});
it('refuses existing playable markers or an unsafe second title without edits',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:existing -->\n## Existing\n\nKeep me.');
 let before=editor.getJSON();expect(()=>prepareUnstructuredPlanForPlay(editor,editor.state)).toThrow('contains playable markers');expect(editor.getJSON()).toEqual(before);
 editor.destroy();mount('# First\n\nNotes.\n\n# Second\n\nMore notes.');
 before=editor.getJSON();expect(()=>prepareUnstructuredPlanForPlay(editor,editor.state)).toThrow('one title');expect(editor.getJSON()).toEqual(before);
});
it('refuses a Plan that changed after preparation was requested',()=>{
 mount('An opening note.');const captured=editor.state;editor.commands.insertContent(' New text.');
 const before=editor.getJSON();expect(()=>prepareUnstructuredPlanForPlay(editor,captured)).toThrow('changed');expect(editor.getJSON()).toEqual(before);
});
it.each(['# Adventure','## Arrival\n\n## Finale'])('does not create an empty Play session from headings alone',source=>{
 mount(source);const before=editor.getJSON();
 expect(()=>prepareUnstructuredPlanForPlay(editor,editor.state)).toThrow('adventure notes');
 expect(editor.getJSON()).toEqual(before);
});
it('does not start an empty first section when later sections contain notes',()=>{
 mount('## Arrival\n\n## Finale\n\nThe spirits awaken.');const before=editor.getJSON();
 expect(()=>prepareUnstructuredPlanForPlay(editor,editor.state)).toThrow('first section');
 expect(editor.getJSON()).toEqual(before);
});
it('keeps an inline map as meaningful content in the first playable section',()=>{
 mount('## Arrival\n\n![Map](dmb-media:73b40978-e638-4ab3-992d-5dc493e8d229 "dmb-image:v1 width=60 collapsed=true")\n\n## Finale\n\nThe spirits awaken.');
 const before=editor.getJSON().content!;
 prepareUnstructuredPlanForPlay(editor,editor.state);
 expect(editor.getJSON().content![2]).toEqual(before[1]);
 expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toContain('dmb-media:73b40978-e638-4ab3-992d-5dc493e8d229');
});
it('adds a Scene to an existing single Beat without moving its original notes',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:opening beat_kind=spine -->\n## Opening\n\nThe ferryman waits.');
 const before=editor.getJSON().content!;
 addOpeningSceneToSingleBeat(editor,editor.state);
 const after=editor.getJSON().content!;
 expect(after[0]).toEqual(before[0]);expect(after.slice(2)).toEqual(before.slice(1));
 expect(indexPlayableStructureV2(editor.getJSON())).toMatchObject({status:'ready',index:{scenes:[expect.objectContaining({beatId:'beat:opening'})]}});
});
it('does not reparent an existing Scene or Choice',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:opening -->\n## Opening\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:existing -->\n### Existing\n\nNotes.');
 const before=editor.getJSON();expect(()=>addOpeningSceneToSingleBeat(editor,editor.state)).toThrow('playable structure tools');expect(editor.getJSON()).toEqual(before);
});
it('explicitly creates a v2 Beat and Scene on a blank Plan, preserving IDs through rename/undo/redo/reload',()=>{
 mount();const beat=insert('beat');expect(beat).toMatch(/^beat:/);
 const scene=insert('scene');expect(scene).toMatch(/^scene:/);
 editor.commands.insertContent('Eastern approach');
 const source=tiptapJsonToSemanticMarkdown(editor.getJSON());expect(source).toContain(`kind=beat id=${beat} beat_kind=spine`);expect(source).toContain(`kind=scene id=${scene}`);expect(source).toContain('Eastern approach');
 expect(indexPlayableStructureV2(editor.getJSON()).status).toBe('ready');
 editor.commands.undo();editor.commands.redo();expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toBe(source);
 editor.commands.setContent(markdownToTiptapDoc(source).doc);expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toBe(source);
});
it('keeps ordinary headings ordinary and appends a fresh typed Beat after authored source material',()=>{
 mount('# Session\n\n## Ordinary heading\n\nSource: [Mirathorn](https://example.com/source)\n\nA saved quotation.');
 const before=editor.getJSON().content!;insert('beat');expect(editor.getJSON().content?.slice(0,before.length)).toEqual(before);
 expect(editor.getJSON().content?.[1].attrs?.playableElementKind).toBeNull();
});
it('preserves legacy v1 and inserts Beats only within the current Scene before the next root heading',()=>{
 mount('<!-- dmb-playable-element:v1 kind=scene id=scene:first -->\n## First\n\nBody.\n\n## GM instructions\n\nKeep this.');
 expect(planStructureActions(editor).map(x=>x.label)).toEqual(['Add Scene','Add Beat to this Scene']);
 editor.commands.setTextSelection(3);const id=insert('beat');const saved=tiptapJsonToSemanticMarkdown(editor.getJSON());
 expect(saved.indexOf(`id=${id}`)).toBeLessThan(saved.indexOf('## GM instructions'));expect(saved).not.toContain('v2');
 editor.commands.setTextSelection(editor.state.doc.content.size-1);expect(()=>insert('beat')).toThrow('cursor');
});
it('does not attach a Scene to a previous Beat across an ordinary root heading',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:first beat_kind=spine -->\n## First\n\nBody.\n\n## Notes\n\nKeep notes.');
 editor.commands.setTextSelection(editor.state.doc.content.size-1);const before=editor.getJSON();expect(()=>insert('scene')).toThrow('cursor');expect(editor.getJSON()).toEqual(before);
});
it('rejects stale selection, silent read-only transition and malformed or mixed identities without edits',()=>{
 mount();const old=editor.state;editor.commands.insertContent('A');expect(()=>insertPlanStructure(editor,'beat',old)).toThrow('changed');
 editor.setEditable(false,false);const before=editor.getJSON();expect(()=>insert('beat')).toThrow('editable');expect(editor.getJSON()).toEqual(before);
});
it.each([
 '<!-- dmb-playable-element:v1 kind=scene id=scene:first -->\n## First\n\n<!-- dmb-playable-element:v2 kind=beat id=beat:second -->\n## Second',
 '<!-- dmb-playable-element:v1 kind=scene id=scene:first -->\n## First\n\n<!-- dmb-playable-element:v1 kind=scene id=scene:first -->\n## Duplicate',
])('blocks unsupported structure without regenerating identities',source=>{
 mount(source);const before=editor.getJSON();expect(()=>insert('beat')).toThrow();expect(editor.getJSON()).toEqual(before);
});
it('preserves sibling Beat order and existing Scene identity when appending a child',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:first beat_kind=spine -->\n## First\n\nBody.\n\n<!-- dmb-playable-element:v2 kind=beat id=beat:second beat_kind=optional -->\n## Second\n\nOther body.');
 editor.commands.setTextSelection(3);const id=insert('scene');const source=tiptapJsonToSemanticMarkdown(editor.getJSON());
 expect(source.indexOf(`id=${id}`)).toBeLessThan(source.indexOf('id=beat:second'));expect(source).toContain('Other body.');
});

it('rejects a stale caret and selection spanning distinct root Beats',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:first -->\n## First\n\nBody.\n\n<!-- dmb-playable-element:v2 kind=beat id=beat:second -->\n## Second\n\nOther.');
 const state=editor.state;editor.commands.setTextSelection(editor.state.doc.content.size-1);expect(()=>insertPlanStructure(editor,'scene',state)).toThrow('changed');
 editor.commands.setTextSelection({from:3,to:editor.state.doc.content.size-1});const before=editor.getJSON();expect(()=>insert('scene')).toThrow('cursor');expect(editor.getJSON()).toEqual(before);
});
it('keeps protected non-roundtrippable spacer content unchanged',()=>{
 mount('# Notes');editor.commands.insertContentAt(editor.state.doc.content.size,{type:'paragraph'});const before=editor.getJSON();expect(()=>insert('beat')).toThrow('round-trip');expect(editor.getJSON()).toEqual(before);
});
it('preserves media references while adding structure',()=>{
 mount('![Map](dmb-media:73b40978-e638-4ab3-992d-5dc493e8d229 "dmb-image:v1 width=60 collapsed=true")');const before=editor.getJSON().content![0];insert('beat');expect(editor.getJSON().content![0]).toEqual(before);
});

it('rejects nested typed structure without changing it',()=>{
 mount();editor.commands.setContent({type:'doc',content:[{type:'blockquote',content:[{type:'heading',attrs:{level:2,playableElementKind:'beat',playableElementId:'beat:nested',playableElementVersion:'v2'},content:[{type:'text',text:'Nested'}]}]}]});const before=editor.getJSON();expect(()=>insert('beat')).toThrow();expect(editor.getJSON()).toEqual(before);
});


function selectHeading(text:string) {
  let position=-1;editor.state.doc.forEach((node,pos)=>{if(node.type.name==='heading'&&node.textContent===text)position=pos+1;});
  expect(position).toBeGreaterThan(0);editor.commands.setTextSelection(position);
}
function promote(kind:'scene'|'beat') {return promotePlanHeading(editor,kind,editor.state);}
it('registers authored Beat/Scene headings in place, preserving body/table and exact IDs through undo and reload',()=>{
 mount('A preparation note.\n\n## Village preparation\n\n### Arrival\n\nLet the party choose.\n\n| Lead | Possibility |\n| --- | --- |\n| Tavern | Meet the keeper |\n\n### Tree\n\nIf investigated, it may react.');
 const original=editor.getJSON();selectHeading('Village preparation');
 expect(planStructureActions(editor)[0]).toMatchObject({operation:'promote',label:'Make this a Beat'});
 const beat=promote('beat');selectHeading('Arrival');expect(planStructureActions(editor)[1].label).toBe('Make this a Scene');const scene=promote('scene');
 selectHeading('Tree');const second=promote('scene');
 const typed=editor.getJSON(),source=tiptapJsonToSemanticMarkdown(typed);
 expect(typed.content?.map(node=>node.content)).toEqual(original.content?.map(node=>node.content));
 expect(indexPlayableStructureV2(typed)).toMatchObject({status:'ready',index:{beatOrder:[beat],scenes:[{sceneId:scene,beatId:beat},{sceneId:second,beatId:beat}]}});
 editor.commands.undo();expect(editor.getJSON().content?.at(-2)?.attrs?.playableElementId).toBeNull();
 editor.commands.redo();expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toBe(source);
 editor.commands.setContent(markdownToTiptapDoc(source).doc);expect(editor.getJSON()).toEqual(typed);
 expect(source).toContain('| Tavern | Meet the keeper |');
});
it('refuses Scene promotion across an ordinary root heading without attaching to an earlier Beat',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:first -->\n## First\n\n### Inside\n\nBody.\n\n## Unrelated notes\n\n### Outside\n\nKeep this.');
 selectHeading('Outside');const before=editor.getJSON();
 expect(planStructureActions(editor)[1]).toMatchObject({operation:'promote',disabledReason:'Place the cursor inside a Beat first.'});
 expect(()=>promote('scene')).toThrow('cursor');expect(editor.getJSON()).toEqual(before);
 selectHeading('Inside');expect(()=>promote('scene')).not.toThrow();
});
it('refuses an otherwise valid Beat promotion that would reparent an existing Scene and its Choice',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:first -->\n## First\n\n## Notes\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:existing -->\n### Existing\n\nBody.\n\n<!-- dmb-playable-element:v2 kind=choice id=choice:existing scene=scene:existing -->\n#### Current choice');
 selectHeading('Notes');const before=editor.getJSON();expect(()=>promote('beat')).toThrow('relationship');expect(editor.getJSON()).toEqual(before);
});
it('preserves other Beats and existing Scene ownership when registering a new child before them',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:first -->\n## First\n\n### Authored arrival\n\nTable or prose.\n\n<!-- dmb-playable-element:v2 kind=beat id=beat:second -->\n## Second\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:existing -->\n### Existing\n\nKeep this.');
 selectHeading('Authored arrival');const id=promote('scene');
 expect(indexPlayableStructureV2(editor.getJSON())).toMatchObject({status:'ready',index:{scenes:[{sceneId:id,beatId:'beat:first'},{sceneId:'scene:existing',beatId:'beat:second'}]}});
});
it('refuses stale, nested, marked, multi-heading and v1 promotion with no document mutation',()=>{
 mount('## Session\n\n### Arrival\n\nBody.');selectHeading('Session');const stale=editor.state;selectHeading('Arrival');
 expect(()=>promotePlanHeading(editor,'beat',stale)).toThrow('changed');
 editor.commands.setTextSelection({from:1,to:editor.state.doc.content.size-1});let before=editor.getJSON();expect(()=>promote('beat')).toThrow('heading');expect(editor.getJSON()).toEqual(before);
 editor.commands.setContent(markdownToTiptapDoc('<!-- dmb-playable-element:v1 kind=scene id=scene:old -->\n## Old\n\n## Ordinary').doc);
 selectHeading('Ordinary');before=editor.getJSON();expect(()=>promote('beat')).toThrow('Beat-first');expect(editor.getJSON()).toEqual(before);
 selectHeading('Old');expect(()=>promote('scene')).toThrow();expect(editor.getJSON()).toEqual(before);
 editor.commands.setContent({type:'doc',content:[{type:'blockquote',content:[{type:'heading',attrs:{level:2},content:[{type:'text',text:'Nested'}]}]}]});editor.commands.setTextSelection(2);
 before=editor.getJSON();expect(()=>promote('beat')).toThrow('heading');expect(editor.getJSON()).toEqual(before);
 editor.setEditable(false,false);expect(()=>promote('beat')).toThrow('editable');
});
it('refuses promotion in a card-scoped editor instead of claiming an identity was applied',async()=>{
 const {PlanCardEditing,setPlanCardScope}=await import('./planCardEditing');
 mount();editor.destroy();editor=new Editor({element:document.body.appendChild(document.createElement('div')),extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,PlanCardEditing],editorProps:{handleScrollToSelection:()=>true},content:markdownToTiptapDoc('<!-- dmb-playable-element:v2 kind=beat id=beat:first -->\n## First\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:existing -->\n### Existing\n\n### Ordinary\n\nBody.').doc});
 setPlanCardScope(editor,{active:true,sceneId:'scene:existing'});selectHeading('Ordinary');const before=editor.getJSON();
 expect(planStructureActions(editor)[1].disabledReason).toContain('structure controls');
 expect(planStructureActions(editor, true)[1].disabledReason).toBeNull();
 expect(()=>promote('scene')).toThrow('structure controls');
 expect(editor.getJSON()).toEqual(before);
});

it('does not regenerate an existing current identity or register non-roundtrippable content',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:kept beat_kind=optional -->\n## Kept\n\nBody.');selectHeading('Kept');let before=editor.getJSON();
 expect(()=>promote('beat')).toThrow('heading');expect(editor.getJSON()).toEqual(before);
 editor.commands.setContent(markdownToTiptapDoc('## Authored heading\n\nBody.').doc);selectHeading('Authored heading');
 editor.commands.insertContentAt(editor.state.doc.content.size,{type:'paragraph'});selectHeading('Authored heading');before=editor.getJSON();
 expect(()=>promote('beat')).toThrow('round-trip');expect(editor.getJSON()).toEqual(before);
});


it('keeps a named table inside the current Beat without offering to promote its caption',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:first beat_kind=spine -->\n## First\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:first -->\n### Arrival\n\n## Tactics\n\n| Actor | Move |\n| --- | --- |\n| Guard | Wait |\n\nAfter the table.');
 selectHeading('Tactics');
 expect(planStructureActions(editor)[0].operation).toBe('insert');
 editor.commands.setTextSelection(editor.state.doc.content.size-1);
 expect(planStructureActions(editor)[1].disabledReason).toBeNull();
 const scene=insert('scene');
 const indexed=indexPlayableStructureV2(editor.getJSON());
 expect(indexed).toMatchObject({status:'ready',index:{scenes:[{sceneId:'scene:first',beatId:'beat:first'},{sceneId:scene,beatId:'beat:first'}]}});
 expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toContain('## Tactics');
});


function selectText(text:string){
 let found=-1;editor.state.doc.descendants((node,pos)=>{if(node.isText&&node.text===text)found=pos;});
 expect(found).toBeGreaterThan(-1);editor.commands.setTextSelection(found+1);
}
const decisionSource='<!-- dmb-playable-element:v2 kind=beat id=beat:one -->\n## Rehearsal\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:one -->\n### First Scene\n\nDiscuss before initiative.\n\n| Object | State |\n| --- | --- |\n| Box | Closed |\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:two -->\n### Second Scene\n\nPreserve this.\n\n## Unrelated notes\n\nKeep notes.';
it('authors a current scene-associated Choice and editable Options through exact round-trip and undo',()=>{
 mount(decisionSource);selectText('Discuss before initiative.');
 const before=editor.getJSON();const choice=insertPlanStructure(editor,'choice',editor.state);
 editor.commands.insertContent('How do we approach?');
 let indexed=indexPlayableStructureV2(editor.getJSON());expect(indexed).toMatchObject({status:'ready',index:{choices:[{choiceId:choice,sceneId:'scene:one',beatId:'beat:one'}]}});
 const optionId=insertPlanStructure(editor,'option',editor.state);editor.commands.insertContent('Withdraw and reassess');
 indexed=indexPlayableStructureV2(editor.getJSON());expect(indexed.status).toBe('ready');if(indexed.status!=='ready')return;
 expect(indexed.index.options).toHaveLength(3);expect(indexed.index.options.map(x=>x.choiceId)).toEqual([choice,choice,choice]);
 expect(indexed.index.options.every(x=>x.activates.length===0&&x.suppresses.length===0)).toBe(true);
 const source=tiptapJsonToSemanticMarkdown(editor.getJSON());expect(source.indexOf('How do we approach?')).toBeLessThan(source.indexOf('### Second Scene'));
 expect(source).toContain(`kind=option id=${optionId}`);expect(source).toContain('| Box | Closed |');
 const outside=editor.getJSON().content!.filter(n=>n.attrs?.playableElementKind!=='choice'&&n.type!=='bulletList');expect(outside).toEqual(before.content);
 editor.commands.undo();editor.commands.redo();expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toBe(source);
 editor.commands.setContent(markdownToTiptapDoc(source).doc);expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toBe(source);
});
it('authors a Beat-level Choice only in its own body, and refuses root barriers and crossed selections',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:one -->\n## Beat\n\nBeat body.\n\n## Ordinary notes\n\nOutside.');
 selectText('Beat body.');const choice=insertPlanStructure(editor,'choice',editor.state);
 expect(indexPlayableStructureV2(editor.getJSON())).toMatchObject({status:'ready',index:{choices:[{choiceId:choice,sceneId:null,beatId:'beat:one'}]}});
 selectText('Outside.');const before=editor.getJSON();expect(()=>insertPlanStructure(editor,'choice',editor.state)).toThrow('cursor');expect(editor.getJSON()).toEqual(before);
 editor.commands.setTextSelection({from:3,to:editor.state.doc.content.size-1});expect(()=>insertPlanStructure(editor,'choice',editor.state)).toThrow('cursor');
});
it('refuses Option outside a Choice and stale, readonly and historical decision creation without mutation',()=>{
 mount(decisionSource);selectText('Discuss before initiative.');let before=editor.getJSON();expect(()=>insertPlanStructure(editor,'option',editor.state)).toThrow('cursor');expect(editor.getJSON()).toEqual(before);
 const stale=editor.state;editor.commands.insertContent('Changed');before=editor.getJSON();expect(()=>insertPlanStructure(editor,'choice',stale)).toThrow('changed');expect(editor.getJSON()).toEqual(before);
 editor.setEditable(false);expect(()=>insertPlanStructure(editor,'choice',editor.state)).toThrow('editable');editor.setEditable(true);
 mount('<!-- dmb-playable-element:v1 kind=scene id=scene:first -->\n## Old Scene');before=editor.getJSON();expect(()=>insertPlanStructure(editor,'choice',editor.state)).toThrow('current Beat-first');expect(editor.getJSON()).toEqual(before);
});


it('keeps existing option edges and sibling Scene/Choice ownership while appending a fresh option',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:first -->\n## Beat\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:first -->\n### Scene\n\n<!-- dmb-playable-element:v2 kind=choice id=choice:first scene=scene:first -->\n### Approach\n\n<!-- dmb-playable-element:v2 kind=option id=option:old activates=beat:later -->\n- Talk\n\n<!-- dmb-playable-element:v2 kind=choice id=choice:second scene=scene:first -->\n### Later choice\n\n<!-- dmb-playable-element:v2 kind=option id=option:second suppresses=beat:later -->\n- Wait\n\n<!-- dmb-playable-element:v2 kind=beat id=beat:later beat_kind=optional -->\n## Later');
 selectText('Talk');const before=indexPlayableStructureV2(editor.getJSON());const fresh=insertPlanStructure(editor,'option',editor.state);const after=indexPlayableStructureV2(editor.getJSON());
 expect(before.status).toBe('ready');expect(after.status).toBe('ready');if(before.status!=='ready'||after.status!=='ready')return;
 expect(after.index.options.filter(x=>x.optionId!==fresh)).toEqual(before.index.options.map((x,i)=>({...x,order:i===0?0:2})));
 expect(after.index.choices.map(x=>[x.choiceId,x.sceneId,x.beatId])).toEqual(before.index.choices.map(x=>[x.choiceId,x.sceneId,x.beatId]));
 expect(after.index.options.find(x=>x.optionId===fresh)).toMatchObject({choiceId:'choice:first',activates:[],suppresses:[]});
});
it('uses caption/table descendants as Scene context, but refuses nested typed or mixed structure',()=>{
 mount(decisionSource.replace('| Object | State |','## Equipment\n\n| Object | State |'));selectText('Box');
 const choice=insertPlanStructure(editor,'choice',editor.state);expect(indexPlayableStructureV2(editor.getJSON())).toMatchObject({status:'ready',index:{choices:[{choiceId:choice,sceneId:'scene:one'}]}});
 editor.commands.setContent({type:'doc',content:[{type:'blockquote',content:[{type:'heading',attrs:{level:2,playableElementKind:'beat',playableElementId:'beat:nested',playableElementVersion:'v2'},content:[{type:'text',text:'Nested'}]}]}]});let before=editor.getJSON();expect(()=>insertPlanStructure(editor,'choice',editor.state)).toThrow();expect(editor.getJSON()).toEqual(before);
 mount(decisionSource+'\n\n<!-- dmb-playable-element:v1 kind=scene id=scene:old -->\n## Old');selectText('Discuss before initiative.');before=editor.getJSON();expect(()=>insertPlanStructure(editor,'choice',editor.state)).toThrow();expect(editor.getJSON()).toEqual(before);
});
it('refuses decision creation in card scope and non-roundtrippable drafts',async()=>{
 const {PlanCardEditing,setPlanCardScope}=await import('./planCardEditing');
 mount();editor.destroy();editor=new Editor({element:document.body.appendChild(document.createElement('div')),extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,PlanCardEditing],editorProps:{handleScrollToSelection:()=>true},content:markdownToTiptapDoc(decisionSource).doc});
 setPlanCardScope(editor,{active:true,sceneId:'scene:one'});selectText('Discuss before initiative.');let before=editor.getJSON();expect(()=>insertPlanStructure(editor,'choice',editor.state)).toThrow('Open Document');expect(editor.getJSON()).toEqual(before);
 setPlanCardScope(editor,{active:false});editor.commands.insertContentAt(editor.state.doc.content.size,{type:'paragraph'});selectText('Discuss before initiative.');before=editor.getJSON();expect(()=>insertPlanStructure(editor,'choice',editor.state)).toThrow('round-trip');expect(editor.getJSON()).toEqual(before);
});


it('keeps ordinary H3 within the Beat before its first Scene, but never falls back after a Scene',()=>{
 mount('<!-- dmb-playable-element:v2 kind=beat id=beat:one -->\n## Beat\n\n### Preparation notes\n\nBefore a Scene.\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:one -->\n### Scene\n\nScene body.\n\n### Closing notes\n\nAfter a Scene.');
 selectText('Before a Scene.');const choice=insertPlanStructure(editor,'choice',editor.state);
 expect(indexPlayableStructureV2(editor.getJSON())).toMatchObject({status:'ready',index:{choices:[{choiceId:choice,beatId:'beat:one',sceneId:null}]}});
 selectText('After a Scene.');const before=editor.getJSON();expect(()=>insertPlanStructure(editor,'choice',editor.state)).toThrow('cursor');expect(editor.getJSON()).toEqual(before);
});


it.each(['choice','option'] as const)('preserves every existing Play body through %s insertion after ordinary subsections and tables',async kind=>{
 const {slicePlayableBodies}=await import('../playSurface/runbook/nativeRunbookProjection');
 const body='<!-- dmb-playable-element:v2 kind=beat id=beat:one -->\n## Beat\n\nBeat prose.\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:one -->\n### Scene\n\nScene opening.\n\n'+(kind==='option'?'<!-- dmb-playable-element:v2 kind=choice id=choice:old scene=scene:one -->\n### Existing choice\n\nChoice opening.\n\n<!-- dmb-playable-element:v2 kind=option id=option:old -->\n- Existing option\n\n':'')+'### Ordinary design brief\n\nKeep the design with its original owner.\n\n## Named tactics\n\n| Actor | Action |\n| --- | --- |\n| Guardian | Wait |\n\nTrailing cue.\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:two -->\n### Next scene\n\nNext scene body.\n\n## Root instructions\n\nNever attach this to a Scene.';
 mount(body);selectText(kind==='choice'?'Scene opening.':'Choice opening.');
 const before=slicePlayableBodies(editor.getJSON());const inserted=insertPlanStructure(editor,kind,editor.state);const after=slicePlayableBodies(editor.getJSON());
 for(const [id,slice] of before)expect(after.get(id),id).toEqual(slice);
 const source=tiptapJsonToSemanticMarkdown(editor.getJSON());expect(source.indexOf(`id=${inserted}`)).toBeGreaterThan(source.indexOf('Trailing cue.'));expect(source.indexOf(`id=${inserted}`)).toBeLessThan(source.indexOf('### Next scene'));const parsed=editor.schema.nodeFromJSON(markdownToTiptapDoc(source).doc).toJSON();
 for(const [id,slice] of before)expect(slicePlayableBodies(parsed).get(id),id).toEqual(slice);
});

it('splits just one destination and keeps the original option through save and reopen', () => {
 const source = [
  '<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->','## Act one','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->','### Arrival','','Keep this cue.','',
  '<!-- dmb-playable-element:v2 kind=choice id=choice:door -->','### Which door?','',
  '<!-- dmb-playable-element:v2 kind=option id=option:key activates=scene:hall,scene:tower suppresses=scene:cellar -->','- If the key fits','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:hall -->','### Hall','','Keep that cue.','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:tower -->','### Tower','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:cellar -->','### Cellar',
 ].join('\n');
 mount(source);
 const sceneId = insertSceneOnPlanPath(editor, 'option:key', 'scene:hall', 'The locked gate');
 const saved = tiptapJsonToSemanticMarkdown(editor.getJSON());
 expect(saved).toContain('- If the key fits');
 expect(saved).toContain('Keep this cue.');
 expect(saved).toContain('Keep that cue.');
 editor.destroy();
 mount(saved);
 const reopened = indexPlayableStructureV2(editor.getJSON());
 expect(reopened.status).toBe('ready');
 if (reopened.status !== 'ready') throw new Error('Expected a playable Plan');
 const inserted = reopened.index.scenes.find(scene => scene.sceneId === sceneId)!;
 expect(reopened.index.options.find(option => option.optionId === 'option:key')).toMatchObject({
  activates: [inserted.beatId, 'scene:tower'], suppresses: ['scene:cellar'], choiceId: 'choice:door',
 });
 const onward = reopened.index.choices.find(choice => choice.sceneId === sceneId)!;
 expect(reopened.index.options.find(option => option.choiceId === onward.choiceId)?.activates).toEqual(['scene:hall']);
 const before = editor.state.doc;
 expect(() => insertSceneOnPlanPath(editor, 'option:key', 'scene:hall', 'Duplicate')).toThrow('This path changed');
 expect(editor.state.doc).toBe(before);
});

it('inserts a prepared roll table after the intended scene paragraph without touching neighbors', () => {
 mount([
  '<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->','## Act one','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->','### Arrival','','Look for smoke.','','Keep this cue.','',
  '<!-- dmb-playable-element:v2 kind=choice id=choice:door -->','### Which door?','', 'Decide here.', '',
  '<!-- dmb-playable-element:v2 kind=option id=option:key -->','- If the key fits','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:hall -->','### Hall','','Keep that cue.',
 ].join('\n'));
 const cursor = (text: string) => editor.state.doc.descendants((node, pos) => {
  if (node.type.name === 'paragraph' && node.textContent === text) editor.commands.setTextSelection(pos + 2);
 });
 cursor('Look for smoke.');
 expect(canInsertAfterSceneCue(editor)).toBe(true);
 const selected = editor.state;
 const draft = { title: 'Houses lost', sides: 4, rows: [
  { through: 2, outcome: 'One house' }, { through: 4, outcome: 'Two houses' },
 ] };
 expect(() => insertPreparedRollTable(editor, selected, { ...draft, sides: 6 })).toThrow('cover every roll');
 expect(editor.state.doc).toBe(selected.doc);
 cursor('Decide here.');
 expect(canInsertAfterSceneCue(editor)).toBe(false);
 expect(() => insertPreparedRollTable(editor, selected, draft)).toThrow('cursor changed');
 cursor('Look for smoke.');
 insertPreparedRollTable(editor, editor.state, draft);
 const saved = tiptapJsonToSemanticMarkdown(editor.getJSON());
 expect(saved).toMatch(/Look for smoke\.\n\n```dmb-roll-table-v1[\s\S]+?"title":"Houses lost"[\s\S]+?```\n\nKeep this cue/);
 expect(saved).toContain('Keep that cue.');
 expect(editor.state.doc.eq(editor.schema.nodeFromJSON(markdownToTiptapDoc(saved).doc))).toBe(true);
});

it('inserts a same-World statblock revision as a single portable scene reference', () => {
 mount([
  '<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->','## Act one','',
  '<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->','### Arrival','','A twig cracks.','','Keep this cue.',
 ].join('\n'));
 editor.state.doc.descendants((node,pos) => {
  if (node.type.name === 'paragraph' && node.textContent === 'A twig cracks.') editor.commands.setTextSelection(pos + 3);
 });
 const chosen = editor.state;
 const target = { worldId: 'hempholm', draftId: 'draft-a', revisionId: 'rev-exact' };
 expect(() => insertSavedSceneStatblock(editor, chosen, 'other-world', 'Caretaker', target)).toThrow('this World');
 expect(editor.state.doc).toBe(chosen.doc);
 insertSavedSceneStatblock(editor, chosen, target.worldId, 'Caretaker', target);
 const saved = tiptapJsonToSemanticMarkdown(editor.getJSON());
 expect(saved).toContain('A twig cracks.\n\n[Caretaker](/statblock?world=hempholm&draft=draft-a&revision=rev-exact)\n\nKeep this cue.');
 expect(editor.state.doc.eq(editor.schema.nodeFromJSON(markdownToTiptapDoc(saved).doc))).toBe(true);
});

it("inserts a reviewed World reference after the cue and rejects stale or foreign selections", () => {
  mount([
    "<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->", "## Act one", "",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->", "### Arrival", "",
    "Read the note.", "", "Keep this cue.",
  ].join("\n"));
  let nextCue = 0;
  editor.state.doc.descendants((node, pos) => {
    if (node.type.name !== "paragraph") return;
    if (node.textContent === "Read the note.") editor.commands.setTextSelection(pos + 3);
    if (node.textContent === "Keep this cue.") nextCue = pos + 3;
  });
  const chosen = editor.state;
  const pin = { managed_world_id: "hempholm", native_world_id: "native", binding_version: 1,
    revision_id: "head", scope_mode: "world" as const, campaign_id: null };
  expect(() => insertSceneWorldReference(editor, chosen, "other", pin, "ent:caretaker", "Caretaker")).toThrow("this World");
  editor.commands.setTextSelection(nextCue);
  expect(() => insertSceneWorldReference(editor, chosen, "hempholm", pin, "ent:caretaker", "Caretaker")).toThrow("cursor changed");
  expect(editor.state.doc).toBe(chosen.doc);
  editor.commands.setTextSelection(chosen.selection.from);
  insertSceneWorldReference(editor, editor.state, "hempholm", pin, "ent:caretaker", "Caretaker");
  const saved = tiptapJsonToSemanticMarkdown(editor.getJSON());
  expect(saved).toContain("Read the note.\n\n[Caretaker](#dmb-ref:graph-node:ent:caretaker)\n\nKeep this cue.");
  expect(editor.state.doc.eq(editor.schema.nodeFromJSON(markdownToTiptapDoc(saved).doc))).toBe(true);
});

it("attaches an exact citation only inside the named scene and does not duplicate it", () => {
  mount([
    "<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->", "## Act one", "",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->", "### Arrival", "", "Keep this cue.", "",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:yard -->", "### Yard", "", "Keep that cue.",
  ].join("\n"));
  const before = editor.state.doc;
  const ref = "related_11111111-1111-4111-8111-111111111111_22222222-2222-4222-8222-222222222222_0";
  expect(() => attachSavedSceneCitation(editor, "scene:absent", ref, "Read the source")).toThrow("intended scene");
  expect(() => attachSavedSceneCitation(editor, "scene:arrival", "not-a-citation", "Bad")).toThrow("exact source");
  expect(editor.state.doc).toBe(before);
  expect(attachSavedSceneCitation(editor, "scene:yard", ref, "Read the source")).toBe(true);
  const saved = tiptapJsonToSemanticMarkdown(editor.getJSON());
  expect(saved).toContain("### Arrival\n\nKeep this cue.");
  expect(saved).toContain(`### Yard\n\n[Read the source](#dmb-ref:citation:${ref})\n\nKeep that cue.`);
  expect(attachSavedSceneCitation(editor, "scene:yard", ref, "Already linked")).toBe(false);
  expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toBe(saved);
  expect(editor.state.doc.eq(editor.schema.nodeFromJSON(markdownToTiptapDoc(saved).doc))).toBe(true);
  editor.commands.undo();
  expect(editor.state.doc.eq(before)).toBe(true);
});

it("saves scene context roles with the selected scene and rejects foreign or stale references", () => {
  mount([
    "<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->", "## Edge", "",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->", "### Arrival", "", "Keep this cue.", "",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:yard -->", "### Yard", "", "Keep that cue.",
  ].join("\n"), true);
  const pin = { managed_world_id: "elderwyld", native_world_id: "native", binding_version: 1,
    revision_id: "head", scope_mode: "world" as const, campaign_id: null };
  setPlanCardScope(editor, { active: true, sceneId: "scene:arrival" });
  expect(() => addSceneContextReference(editor, "scene:yard", "elderwyld", pin, "ent:edge", "Edge", "Location"))
    .toThrow("intended scene");
  expect(() => addSceneContextReference(editor, "scene:arrival", "other", pin, "ent:edge", "Edge", "Location"))
    .toThrow("this World");
  addSceneContextReference(editor, "scene:arrival", "elderwyld", pin, "ent:edge", "Edge", "Location");
  addSceneContextReference(editor, "scene:arrival", "elderwyld", pin, "ent:edge", "Edge", "Location");
  const saved = tiptapJsonToSemanticMarkdown(editor.getJSON());
  expect(saved.match(/#dmb-ref:graph-node:ent:edge/g)).toHaveLength(1);
  expect(saved).toContain("### Yard\n\nKeep that cue.");
  const reopened = markdownToTiptapDoc(saved).doc;
  const references = worldContextReferences(reopened.content ?? []);
  expect(references).toEqual([{ role: "Location", nodeId: "ent:edge", label: "Edge", explicit: true }]);
  removeSceneContextReference(editor, "scene:arrival", references[0]);
  const cleared = tiptapJsonToSemanticMarkdown(editor.getJSON());
  expect(cleared).not.toContain("#dmb-ref:graph-node");
  expect(cleared).toContain("### Yard\n\nKeep that cue.");
});

it("keeps an explicit Relevant card entry removable without treating nearby prose as metadata", () => {
  const link = { type: "runbookReference", attrs: { refType: "graph-node", refId: "ent:edge", label: "Edge" } };
  const entry = { type: "paragraph", content: [{ type: "text", text: "Relevant: " }, link] };
  const prose = { type: "paragraph", content: [{ type: "text", text: "Location: " }, link, { type: "text", text: " opens at dawn." }] };
  expect(worldContextReferences([prose, entry, prose])).toEqual([
    { role: "Relevant", nodeId: "ent:edge", label: "Edge", explicit: true },
  ]);
  expect(worldContextReferences([prose])).toEqual([{ role: "Relevant", nodeId: "ent:edge", label: "Edge" }]);
});

it("turns three scenes into one undoable fork with two distinct destinations", () => {
  mount("", true);
  editor.commands.clearContent();
  const blank = editor.getJSON();
  const text = "## Gate\n\nMake an offer.\n\n## If accepted\n\nEnter.\n\n## If refused\n\nFace the guard.";
  for (const bad of [text.replace("refused", "accepted"), text.replace("If refused", "Next"),
    text.replace("Enter.", "[Enter](https://example.org)"), text + "\n\n## Also"]) {
    expect(createAdventureBranch(editor, bad)).toBe(false);
    expect(editor.getJSON()).toEqual(blank);
  }
  expect(createAdventureBranch(editor, text)).toBe(true);
  const restored = markdownToTiptapDoc(tiptapJsonToSemanticMarkdown(editor.getJSON())).doc;
  const result = indexPlayableStructureV2(restored);
  if (result.status !== "ready") throw new Error("Expected playable fork");
  const { scenes, options, choices } = result.index;
  expect(scenes).toHaveLength(3);
  expect(choices.map(item => item.sceneId)).toEqual([scenes[0].sceneId]);
  expect(options.map(item => item.activates)).toEqual([[scenes[1].sceneId], [scenes[2].sceneId]]);
  expect(createAdventureBranch(editor, text)).toBe(false);
  editor.commands.undo();
  expect(editor.getJSON()).toEqual(blank);
});

it("adds empty scenes on either side and a beat without moving the original body", () => {
  mount([
    '<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->', '## Act one', '',
    '<!-- dmb-playable-element:v2 kind=scene id=scene:dock -->', '### Dock', '', 'The tide rises.',
  ].join("\n"));
  const after = addOutlineCard(editor, "scene:dock", "after");
  expect(editor.state.selection.$from.parent.type.name).toBe("paragraph");
  const before = addOutlineCard(editor, "scene:dock", "before");
  const last = addOutlineCard(editor, after, "beat");
  renameOutlineItem(editor, "beat:one", "Crossing");
  renameOutlineItem(editor, last, "Road");
  const body = tiptapJsonToSemanticMarkdown(editor.getJSON());
  expect(body).toContain("## Crossing");
  expect(body).toContain("### Road");
  expect(body).toContain("The tide rises.");
  const parsed = indexPlayableStructureV2(markdownToTiptapDoc(body).doc);
  if (parsed.status !== "ready") throw new Error("invalid outline");
  expect(parsed.index.scenes.map(scene => scene.sceneId)).toEqual([before, "scene:dock", after, last]);
  expect(parsed.index.beats).toHaveLength(2);
  expect(parsed.index.scenes[3].beatId).toBe(parsed.index.beats[1].beatId);
});

it("reserves legacy card and parent card display names without changing existing headings", () => {
  mount([
    '<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->', '## Untitled beat', '',
    '<!-- dmb-playable-element:v2 kind=scene id=scene:first -->', '### Untitled scene', '',
    '<!-- dmb-playable-element:v2 kind=scene id=scene:second -->', '### Untitled scene 2',
  ].join("\n"));
  addOutlineCard(editor, "scene:first", "after");
  addOutlineCard(editor, "scene:second", "beat");
  expect(editor.state.doc.content.content.filter(node => node.type.name === "heading").map(node => node.textContent))
    .toEqual(["Untitled beat", "Untitled scene", "Untitled card 3", "Untitled scene 2", "Untitled parent card 2", "Untitled card 4"]);
});

it("deletes only the requested card, retains selection and replaces the final card", () => {
  mount(decisionSource);
  const original = editor.getJSON();
  expect(deleteOutlineCard(editor, "scene:two", "scene:one")).toBe("scene:one");
  expect(editor.getText()).not.toContain("Preserve this.");
  expect(editor.getText()).toContain("Discuss before initiative.");
  editor.commands.undo();
  expect(editor.getJSON()).toEqual(original);
  editor.commands.redo();
  const blank = deleteOutlineCard(editor, "scene:one", "scene:one");
  expect(blank).not.toBe("scene:one");
  expect(editor.getText()).toContain("Untitled card");
  expect(editor.getText()).not.toContain("Discuss before initiative.");
});

it("deletes a parent with its cards without touching adjacent cards", () => {
  mount(decisionSource);
  const other = addOutlineCard(editor, "scene:two", "beat");
  expect(deleteOutlineCard(editor, "beat:one", "scene:two")).toBe(other);
  expect(editor.getText()).not.toContain("Rehearsal");
  expect(editor.getText()).not.toContain("Preserve this.");
  expect(editor.getText()).toContain("Untitled parent card");
});

it("protects incoming routes and removes outgoing choices with their owner", () => {
  mount(decisionSource.replace("Discuss before initiative.",
    "Discuss before initiative.\n\n<!-- dmb-playable-element:v2 kind=choice id=choice:path scene=scene:one -->\n### Route\n\n<!-- dmb-playable-element:v2 kind=option id=option:go activates=scene:two -->\n- Go\n"));
  const before = editor.state.doc;
  expect(() => deleteOutlineCard(editor, "scene:two", "scene:one")).toThrow("links here");
  expect(editor.state.doc).toBe(before);
  expect(deleteOutlineCard(editor, "scene:one", "scene:one")).toBe("scene:two");
  expect(editor.getText()).not.toContain("Route");
});

it.each(["", " scene=scene:one"])("protects choices belonging to other cards (%s)", association => {
  mount(decisionSource + "\n\n<!-- dmb-playable-element:v2 kind=choice id=choice:path" + association + " -->\n### Path\n");
  const before = editor.state.doc;
  expect(() => deleteOutlineCard(editor, "scene:two", "scene:two")).toThrow("owning card");
  expect(editor.state.doc).toBe(before);
});

it("keeps a linked parent accessible when deleting its only card", () => {
  mount(decisionSource.replace("### First Scene", "### Untitled scene") + "\n\n<!-- dmb-playable-element:v2 kind=choice id=choice:path scene=scene:two -->\n### Path\n\n<!-- dmb-playable-element:v2 kind=option id=option:next activates=beat:next -->\n- Continue\n\n<!-- dmb-playable-element:v2 kind=beat id=beat:next beat_kind=spine -->\n## Next\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:last -->\n### Last\n");
  expect(() => deleteOutlineCard(editor, "beat:next", "scene:one")).toThrow("links here");
  expect(deleteOutlineCard(editor, "scene:last", "scene:one")).toBe("scene:one");
  const parsed = indexPlayableStructureV2(editor.getJSON());
  if (parsed.status !== "ready") throw new Error("invalid outline");
  expect(editor.getText()).toContain("Untitled card 2");
  expect(parsed.index.beats[1].sceneOrder).toHaveLength(1);
  expect(parsed.index.beats[1].sceneOrder).not.toContain("scene:last");
  expect(parsed.index.options[0].activates).toEqual(["beat:next"]);
});
