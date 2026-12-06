import type { PlayRunProgress } from "../api/types";
import type { WorldContextReference } from "./worldContextReferences";

type Position = NonNullable<PlayRunProgress["party_positions"]>[string];

export function PartyLocations({ references, progress, disabled, onChange, onOpen }: {
  references: readonly WorldContextReference[];
  progress: PlayRunProgress;
  disabled: boolean;
  onChange: (next: Pick<PlayRunProgress, "party_positions" | "group_locations">) => void;
  onOpen: (nodeId: string, trigger: HTMLElement) => void;
}) {
  const locations = new Map(references.filter(reference => reference.role === "Location").map(entry => [entry.nodeId, entry]));
  const people = new Map(references.filter(reference => reference.role === "Present").map(entry => [entry.nodeId, entry]));
  const groups = Object.keys(progress.group_scene_ids ?? {});
  const groupLocations = progress.group_locations ?? {};
  const positions = progress.party_positions ?? {};

  const locationName = (id: string | undefined) => id && locations.get(id)?.label;
  const locationOptions = [...locations.values()].map(place => <option key={place.nodeId} value={place.nodeId}>{place.label}</option>);
  const placeLink = (id: string | undefined) => id && locationName(id)
    ? <button type="button" onClick={event => onOpen(id, event.currentTarget)}>{locationName(id)}</button> : "Location unset";

  function movePerson(id: string, position: Position) {
    onChange({ party_positions: { ...positions, [id]: position } });
  }

  if (!groups.length && !people.size) return null;

  return <section aria-label="Party locations">
    <h4>Party locations</h4>
    {groups.map(name => (
      <div key={name} className="world-context-panel__group">
        <strong>{name}</strong> · {placeLink(groupLocations[name])}
        <label>Move {name}
          <select value={groupLocations[name] ?? ""} disabled={disabled || !locations.size}
            onChange={event => {
              const location = event.currentTarget.value;
              if (locations.has(location)) onChange({ group_locations: { ...groupLocations, [name]: location } });
            }}>
            <option value="" disabled>Choose a location</option>
            {locationOptions}
          </select>
        </label>
      </div>
    ))}
    {[...people.values()].map(person => {
      const position = positions[person.nodeId];
      const effectiveLocation = position?.location ?? (position?.group ? groupLocations[position.group] : undefined);
      return <div key={person.nodeId} className="world-context-panel__group">
        <button type="button" onClick={event => onOpen(person.nodeId, event.currentTarget)}>{person.label}</button>
        {position?.group ? ` · ${position.group} · ` : " · "}
        {placeLink(effectiveLocation)}
        <label>Move {person.label}
          <select value={position?.location ?? ""} disabled={disabled || !locations.size}
            onChange={event => {
              const location = event.currentTarget.value;
              if (locations.has(location)) movePerson(person.nodeId, { group: null, location });
            }}>
            <option value="" disabled>Choose a location</option>
            {locationOptions}
          </select>
        </label>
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
      </div>;
    })}
  </section>;
}
