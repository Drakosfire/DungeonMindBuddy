import { useId, useState, type ReactNode } from "react";
import { SurfaceContextAction, SurfaceContextSelect } from "../surfaceInteraction/contextHost";
import type { PlayRunProgress } from "../api/types";
import type { WorldContextReference } from "./worldContextReferences";

type Position = NonNullable<PlayRunProgress["party_positions"]>[string];

function PartyRow({ rosterId, label, status, children }: {
  rosterId: string;
  label: string;
  status?: string;
  children: () => ReactNode;
}) {
  const [expanded, setExpanded] = useState(false);
  return <details name={rosterId} className="party-locations__row"
    onToggle={event => setExpanded(event.currentTarget.open)}>
    <summary><strong>{label}</strong>{status && <span>{status}</span>}</summary>
    {expanded && <div className="party-locations__controls">{children()}</div>}
  </details>;
}

export function PartyLocations({ references, startingReferences = [], progress, disabled, onChange, onOpen }: {
  references: readonly WorldContextReference[];
  startingReferences?: readonly WorldContextReference[];
  progress: PlayRunProgress;
  disabled: boolean;
  onChange: (next: Pick<PlayRunProgress, "party_positions" | "group_locations">) => void;
  onOpen: (nodeId: string, trigger: HTMLElement) => void;
}) {
  const rosterId = useId();
  const locations = new Map(references.filter(reference => reference.role === "Location" && reference.nodeId.length <= 200).map(entry => [entry.nodeId, entry]));
  const people = new Map(references.filter(reference => reference.role === "Present" && reference.nodeId.length <= 200).map(entry => [entry.nodeId, entry]));
  const groups = Object.keys(progress.group_scene_ids ?? {});
  const groupLocations = progress.group_locations ?? {};
  const positions = progress.party_positions ?? {};
  const sceneLocations = startingReferences.filter(reference => reference.role === "Location");
  const startingLocation = sceneLocations.length === 1 ? sceneLocations[0].nodeId : undefined;
  const startingPeople = new Set(startingReferences.filter(reference => reference.role === "Present").map(reference => reference.nodeId));

  const locationName = (id: string | undefined) => id && locations.get(id)?.label;
  const locationOptions = () => [...locations.values()].map(place => <option key={place.nodeId} value={place.nodeId}>{place.label}</option>);

  function movePerson(id: string, position: Position) {
    onChange({ party_positions: { ...positions, [id]: position } });
  }

  if (!groups.length && !people.size) return null;

  return <details className="party-locations">
    <summary>Party locations</summary>
    <div className="party-locations__roster">
      {groups.map(name => (
        <PartyRow key={name} rosterId={rosterId} label={name} status={locationName(groupLocations[name])}>
          {() => <>
            {groupLocations[name] && locationName(groupLocations[name]) && <SurfaceContextAction type="button"
              onClick={event => onOpen(groupLocations[name], event.currentTarget)}>Open location</SurfaceContextAction>}
            <label>Move {name}
              <SurfaceContextSelect value={groupLocations[name] ?? ""} disabled={disabled || !locations.size}
                onChange={event => {
                  const location = event.currentTarget.value;
                  if (!locations.has(location)) return;
                  const party_positions = Object.fromEntries(Object.entries(positions).map(([id, position]) =>
                    [id, position.group === name ? { ...position, location: null } : position]));
                  onChange({ group_locations: { ...groupLocations, [name]: location }, party_positions });
                }}>
                <option value="" disabled>Choose a location</option>
                {locationOptions()}
              </SurfaceContextSelect>
            </label>
          </>}
        </PartyRow>
      ))}
      {[...people.values()].map(person => {
        const position = positions[person.nodeId];
        const effectiveLocation = position?.location ?? (position?.group ? groupLocations[position.group]
          : startingPeople.has(person.nodeId) ? startingLocation : undefined);
        const status = [position?.group, locationName(effectiveLocation)].filter(Boolean).join(" · ");
        return <PartyRow key={person.nodeId} rosterId={rosterId} label={person.label} status={status}>
          {() => <>
            <div className="party-locations__links">
              <SurfaceContextAction type="button" onClick={event => onOpen(person.nodeId, event.currentTarget)}>Open character</SurfaceContextAction>
              {effectiveLocation && locationName(effectiveLocation) && <SurfaceContextAction type="button"
                onClick={event => onOpen(effectiveLocation, event.currentTarget)}>Open location</SurfaceContextAction>}
            </div>
            <label>Move {person.label}
              <SurfaceContextSelect value={position?.location ?? ""} disabled={disabled || !locations.size}
                onChange={event => {
                  const location = event.currentTarget.value;
                  if (locations.has(location)) movePerson(person.nodeId, { group: position?.group ?? null, location });
                }}>
                <option value="" disabled>Choose a location</option>
                {locationOptions()}
              </SurfaceContextSelect>
            </label>
            {groups.length > 0 && <label>Group for {person.label}
              <SurfaceContextSelect value={position?.group ?? ""} disabled={disabled}
                onChange={event => {
                  const group = event.currentTarget.value;
                  if (groups.includes(group)) movePerson(person.nodeId, { group, location: null });
                }}>
                <option value="" disabled>Choose a group</option>
                {groups.map(group => <option key={group}>{group}</option>)}
              </SurfaceContextSelect>
            </label>}
          </>}
        </PartyRow>;
      })}
    </div>
  </details>;
}
