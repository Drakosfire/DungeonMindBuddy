import { useId } from "react";
import type { PlayRunProgress } from "../api/types";
import type { WorldContextReference } from "./worldContextReferences";

type Position = NonNullable<PlayRunProgress["party_positions"]>[string];

export function PartyLocations({ references, startingReferences = [], progress, disabled, onChange, onOpen }: {
  references: readonly WorldContextReference[];
  startingReferences?: readonly WorldContextReference[];
  progress: PlayRunProgress;
  disabled: boolean;
  onChange: (next: Pick<PlayRunProgress, "party_positions" | "group_locations">) => void;
  onOpen: (nodeId: string, trigger: HTMLElement) => void;
}) {
  const moveGroup = useId();
  const locations = new Map(references.filter(reference => reference.role === "Location" && reference.nodeId.length <= 200).map(entry => [entry.nodeId, entry]));
  const people = new Map(references.filter(reference => reference.role === "Present" && reference.nodeId.length <= 200).map(entry => [entry.nodeId, entry]));
  const groups = Object.keys(progress.group_scene_ids ?? {});
  const groupLocations = progress.group_locations ?? {};
  const positions = progress.party_positions ?? {};
  const sceneLocations = startingReferences.filter(reference => reference.role === "Location");
  const startingLocation = sceneLocations.length === 1 ? sceneLocations[0].nodeId : undefined;
  const startingPeople = new Set(startingReferences.filter(reference => reference.role === "Present").map(reference => reference.nodeId));

  const locationName = (id: string | undefined) => id && locations.get(id)?.label;
  const locationOptions = [...locations.values()].map(place => <option key={place.nodeId} value={place.nodeId}>{place.label}</option>);
  const placeLink = (id: string | undefined) => id && locationName(id)
    ? <button className="party-location-link" type="button" onClick={event => onOpen(id, event.currentTarget)}>{locationName(id)}</button> : <span className="party-location-unset" title="Location unset">Unset</span>;

  function movePerson(id: string, position: Position) {
    onChange({ party_positions: { ...positions, [id]: position } });
  }

  if (!groups.length && !people.size) return null;

  return <details className="party-locations">
    <summary>Party locations</summary>
    <ul>
      {groups.map(name => (
        <li key={name} className="party-location-row">
          <strong>{name}</strong>{placeLink(groupLocations[name])}
          {locations.size > 0 && <details name={moveGroup} className="party-location-move">
            <summary aria-label={`Move ${name}`}>Move</summary>
            <label>Move {name}
              <select value={groupLocations[name] ?? ""} disabled={disabled || !locations.size}
                onChange={event => {
                  const location = event.currentTarget.value;
                  if (!locations.has(location)) return;
                  const party_positions = Object.fromEntries(Object.entries(positions).map(([id, position]) =>
                    [id, position.group === name ? { ...position, location: null } : position]));
                  onChange({ group_locations: { ...groupLocations, [name]: location }, party_positions });
                }}>
                <option value="" disabled>Choose a location</option>
                {locationOptions}
              </select>
            </label>
          </details>}
        </li>
      ))}
      {[...people.values()].map(person => {
        const position = positions[person.nodeId];
        const effectiveLocation = position?.location ?? (position?.group ? groupLocations[position.group]
          : startingPeople.has(person.nodeId) ? startingLocation : undefined);
        return <li key={person.nodeId} className="party-location-row">
          <span><button className="party-location-link" type="button" onClick={event => onOpen(person.nodeId, event.currentTarget)}>{person.label}</button>
            {position?.group && <small>{position.group}</small>}</span>
          {placeLink(effectiveLocation)}
          {(locations.size > 0 || groups.length > 0) && <details name={moveGroup} className="party-location-move">
            <summary aria-label={`Move ${person.label}`}>Move</summary>
            {locations.size > 0 && <label>Move {person.label}
              <select value={position?.location ?? ""} disabled={disabled || !locations.size}
                onChange={event => {
                  const location = event.currentTarget.value;
                  if (locations.has(location)) movePerson(person.nodeId, { group: position?.group ?? null, location });
                }}>
                <option value="" disabled>Choose a location</option>
                {locationOptions}
              </select>
            </label>}
            {groups.length > 0 && <label>Group for {person.label}
              <select value={position?.group ?? ""} disabled={disabled}
                onChange={event => {
                  const group = event.currentTarget.value;
                  if (groups.includes(group)) movePerson(person.nodeId, { group, location: null });
                }}>
                <option value="" disabled>Choose a group</option>
                {groups.map(group => <option key={group}>{group}</option>)}
              </select>
            </label>}
          </details>}
        </li>;
      })}
    </ul>
  </details>;
}
