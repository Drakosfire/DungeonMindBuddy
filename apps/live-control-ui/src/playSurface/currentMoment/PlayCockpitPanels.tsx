import { RailResizeHandle } from "../../shared/RailResizeHandle";
import { sceneProse } from "../../worldContext/worldContextReferences";
import { Contents, type ContentsEntry } from "../../shared/Contents";
import { memo, useMemo, type RefObject } from "react";

import type {
  NativeRunbookReadyV2,
  NativeRunbookSceneV2,
} from "../runbook/nativeRunbookProjection";
import { selectedOptionForChoice } from "./decisionInteractionModel";

export function locateScene(beats: NativeRunbookReadyV2["beats"], sceneId: string) {
  for (const beat of beats) {
    const scene = beat.scenes.find(entry => entry.id === sceneId);
    if (scene) return { beat, scene };
  }
  return null;
}

export function sceneInAnyBeat(deck: NativeRunbookReadyV2, sceneId: string) {
  return locateScene(deck.beats, sceneId)?.scene ?? null;
}

function runSceneEntries(deck: NativeRunbookReadyV2, currentSceneId: string | null) {
  const destinations = new Map(deck.beats.flatMap(beat => [
    ...beat.scenes.map(scene => [scene.id, { sceneId: scene.id, sceneTitle: scene.title }] as const),
    ...(beat.scenes[0] ? [[beat.id, {
      sceneId: beat.scenes[0].id, sceneTitle: `${beat.title} (opens ${beat.scenes[0].title})`,
    }] as const] : []),
  ]));
  const targetsByOption = new Map(deck.structure.options.map(option => [option.optionId, option.activates]));
  return deck.beats.flatMap(beat => {
    const entries = beat.scenes.map(scene => {
      const paths: NonNullable<ContentsEntry["paths"]>[number][] = [];
      return { ...sceneProse(scene), groupTitle: beat.title, current: scene.id === currentSceneId, paths };
    });
    const byId = new Map(entries.map(entry => [entry.id, entry]));
    for (const choice of beat.choices) {
      const sourceId = choice.sceneId;
      const source = sourceId ? byId.get(sourceId) : entries[0];
      if (!source) continue;
      for (const option of choice.options) {
        for (const targetId of targetsByOption.get(option.id) ?? []) {
          const target = destinations.get(targetId);
          if (target) source.paths.push({ ...target, optionId: option.id, targetId, label: option.title });
        }
      }
    }
    return entries;
  });
}

export const PlaySceneOutline = memo(function PlaySceneOutline({
  deck,
  currentSceneId,
  inspectedSceneId,
  collapsed,
  onToggle,
  onInspect,
  toggleRef,
  compact,
  returnFocusRef,
  fallbackFocusRef,
}: {
  deck: NativeRunbookReadyV2;
  currentSceneId: string | null;
  inspectedSceneId: string | null;
  collapsed: boolean;
  onToggle: () => void;
  onInspect: (scene: NativeRunbookSceneV2) => void;
  toggleRef: RefObject<HTMLButtonElement | null>;
  compact: boolean;
  returnFocusRef: RefObject<HTMLButtonElement | null>;
  fallbackFocusRef: RefObject<HTMLButtonElement | null>;
}) {
  const entries = useMemo(() => collapsed ? [] : runSceneEntries(deck, currentSceneId), [collapsed, deck, currentSceneId]);
  const owner = "world_id" in deck.run ? deck.run.world_id : "local";
  return <aside className={`play-cockpit-rail play-outline${collapsed ? " is-collapsed" : ""}`}
    data-testid="play-beat-context">
    <Contents resizeOwner=".play-cockpit-shell" showPathsInList={false} flowMemoryKey={`adventure-flow:${owner}:${deck.run.playable_artifact_id}`} entries={entries} selectedId={inspectedSceneId ?? currentSceneId}
      visible={!collapsed} expanded={!collapsed} onExpandedChange={() => onToggle()}
      toggleRef={toggleRef} toggleTestId="play-beat-context-toggle"
      bodyId="play-outline-body" bodyTestId="play-outline-body" compact={compact}
      dismissFocusRef={compact ? returnFocusRef : toggleRef}
      fallbackDismissFocusRef={compact ? fallbackFocusRef : undefined}
      onSelect={id => { const scene = sceneInAnyBeat(deck, id); if (scene) onInspect(scene); }} />
  </aside>;
});

export const PlayRecordedOutcomes = memo(function PlayRecordedOutcomes({
  deck,
  collapsed,
  onToggle,
  onInspect,
}: {
  deck: NativeRunbookReadyV2;
  collapsed: boolean;
  onToggle: () => void;
  onInspect: (scene: NativeRunbookSceneV2) => void;
}) {
  const selections = deck.run.progress.selections;
  // Resolve only saved targets during the notes scan. Null marks an unresolved scene.
  let targets: Map<string, NativeRunbookSceneV2 | null> | undefined;
  const decisions = collapsed ? [] : deck.beats.flatMap((beat) => beat.choices.flatMap((choice) => {
    const option = selectedOptionForChoice(choice, selections);
    if (!option) return [];
    if (choice.sceneId) (targets ??= new Map()).set(choice.sceneId, null);
    return [{ beat, choice, option }];
  }));
  const sceneNotes = collapsed ? [] : deck.beats.flatMap((beat) => beat.scenes.flatMap((scene) => {
    const id = scene.id;
    if (targets?.get(id) === null) targets.set(id, scene);
    const note = deck.run.progress.notes_by_element_id[id]?.trim();
    return note ? [{ beat, scene, note }] : [];
  }));

  return (
    <aside
      className={`play-cockpit-rail play-recorded-outcomes${collapsed ? " is-collapsed" : ""}`}
      data-testid="play-at-a-glance"
    >
      {!collapsed && <RailResizeHandle label="Resize Run record" owner=".play-cockpit-shell" property="--run-record-width" edge="left" fraction={.22} />}
      <button
        type="button"
        className="play-rail-toggle"
        data-testid="play-at-a-glance-toggle"
        aria-expanded={!collapsed}
        aria-controls="play-recorded-outcomes-body"
        aria-label={`${collapsed ? "Expand" : "Collapse"} saved choices and notes`}
        onClick={onToggle}
      >
        Saved choices &amp; notes
      </button>
      {collapsed ? null : (
        <div id="play-recorded-outcomes-body" className="play-rail-body" data-testid="play-recorded-outcomes-body">
          <p className="play-outcomes-caveat">Current Run state</p>
          <section aria-labelledby="play-recorded-decisions-heading">
            <h2 id="play-recorded-decisions-heading">Saved choices</h2>
            {decisions.length === 0 ? (
              <p className="play-muted" data-testid="play-recorded-choices-empty">No choices recorded yet.</p>
            ) : (
              <ol className="play-outcome-list" data-testid="play-recorded-choices">
                {decisions.map(({ beat, choice, option }) => {
                  const scene = choice.sceneId ? targets?.get(choice.sceneId) : null;
                  return (
                    <li key={choice.id} data-choice-id={choice.id}>
                      <span className="play-outcome-label">{choice.title}</span>
                      <strong>{option.title}</strong>
                      <span className="play-outcome-context">{scene?.title ?? beat.title}</span>
                      {scene ? (
                        <button type="button" onClick={() => onInspect(scene)}>
                          Open scene
                        </button>
                      ) : null}
                    </li>
                  );
                })}
              </ol>
            )}
          </section>
          <section aria-labelledby="play-recorded-notes-heading">
            <h2 id="play-recorded-notes-heading">Scene notes</h2>
            {sceneNotes.length === 0 ? (
              <p className="play-muted" data-testid="play-recorded-notes-empty">No scene notes saved yet.</p>
            ) : (
              <ul className="play-outcome-list" data-testid="play-recorded-notes">
                {sceneNotes.map(({ beat, scene, note }) => (
                  <li key={scene.id} data-scene-id={scene.id}>
                    <span className="play-outcome-context">{beat.title}</span>
                    <button type="button" className="play-outcome-scene" onClick={() => onInspect(scene)}>
                      {scene.title}
                    </button>
                    <p>{note}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </aside>
  );
});
