import type {SavedLineup} from "../api/buildConstructionStream";
import {usePublishLineup} from "../agentInteraction/savedLineup";
import {useEffect, useState} from 'react';
import {interceptPrimaryNavigationClick} from '../chrome/appNavigation';
import {combatEncounterHref, readCombatEncounterTarget} from './combatEncounterLocation';
import {assertSceneTemplate, getSceneTemplate, type PlanEncounterContext} from './sceneTemplatesApi';

type Card = Pick<PlanEncounterContext, 'worldId' | 'documentId' | 'sceneId'>;
const changes = new EventTarget();
const cardKey = (card: Card) => JSON.stringify([card.worldId, card.documentId, card.sceneId]);

// Notify only after persistence. The server remains authoritative for roster size.
export function refreshCardEncounter(card: Card) {
  changes.dispatchEvent(new Event(cardKey(card)));
}

export function CardCombatLink({context}: {context: PlanEncounterContext}) {
  return <BoundLink key={cardKey(context)} card={context}/>;
}

function BoundLink({card: {worldId, documentId, sceneId}}: {card: Card}) {
  const [link, setLink] = useState<{href: string; count: number; saved?:SavedLineup} | null>(null);
  usePublishLineup(worldId,link?.saved,{documentId,sceneId});
  useEffect(() => {
    const card = {worldId, documentId, sceneId};
    const key = cardKey(card);
    let generation = 0;
    async function load() {
      const reading = ++generation;
      // Keep navigation stable, but retire the old revision before a new Send.
      setLink(current=>current?.saved ? {href:current.href,count:current.count} : current);
      try {
        const view = await getSceneTemplate(card);
        if (generation !== reading) return;
        if (view?.scene_present !== true) return setLink(null);
        const {encounter} = assertSceneTemplate(view, card);
        const href = combatEncounterHref({worldId, encounterId: encounter.encounter_id});
        if (!Array.isArray(encounter.draft.entities) || readCombatEncounterTarget(href) === 'invalid') {
          return setLink(null);
        }
        setLink({href, count: encounter.draft.entities.length,
          saved:{encounter_id:encounter.encounter_id,revision:encounter.revision}});
      } catch {
        if (generation === reading) setLink(null);
      }
    }
    void load();
    changes.addEventListener(key, load);
    window.addEventListener('focus', load);
    return () => {
      generation++;
      changes.removeEventListener(key, load);
      window.removeEventListener('focus', load);
    };
  }, [worldId, documentId, sceneId]);

  return link && <a href={link.href} className="card-combat-link" onClick={interceptPrimaryNavigationClick}>
    Open combat ({link.count})
  </a>;
}
