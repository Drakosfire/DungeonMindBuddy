import { describe, expect, it, vi } from "vitest";

import { FIXTURE_DOC_ID } from "../planSurface/config/planSessionDescriptor";
import { validateSurfaceInteractionPublication } from "../surfaceInteraction/publication";
import { buildSurfaceInteractionIdentity } from "../surfaceInteraction/surfaceIdentity";
import type { SurfaceInteractionPublication } from "../surfaceInteraction/types";
import {
  adaptProjectionSurfaceToNeutralBase,
} from "./surfaceInteractionCompat";
import { validateProjectionSurfacePublication } from "./projectionSurfacePublication";
import {
  bindSurfaceInteractionLease,
  createLeaseCallbackGate,
  createSurfaceInteractionLeaseToken,
  updateSurfaceInteractionLease,
  wrapPublicationCallbacks,
} from "./surfaceInteractionLease";

function makePublication(overrides: Partial<SurfaceInteractionPublication> = {}): SurfaceInteractionPublication {
  return {
    surfaceId: "plan",
    label: "Plan",
    identity: buildSurfaceInteractionIdentity({ surfaceId: "plan", instanceParts: ["plan", "doc-1"] }),
    canvas: null,
    agentContext: null,
    tools: [],
    editCommands: [],
    projections: [],
    projectionBindings: [],
    ...overrides,
  };
}

function makeGate(getSnapshot: () => ReturnType<typeof bindSurfaceInteractionLease> | null) {
  return createLeaseCallbackGate(() => getSnapshot());
}

describe("surfaceInteractionLease", () => {
  it("bind allocates a fresh token for valid, invalid, and null inputs", () => {
    const gate = makeGate(() => null);
    const valid = bindSurfaceInteractionLease(makePublication(), "legacy_projection", gate);
    const invalid = bindSurfaceInteractionLease({ surfaceId: "" }, "legacy_projection", gate);
    const empty = bindSurfaceInteractionLease(null, "legacy_projection", gate);
    expect(valid.token).not.toBe(invalid.token);
    expect(valid.token).not.toBe(empty.token);
    expect(valid.effectivePublication).not.toBeNull();
    expect(invalid.effectivePublication).toBeNull();
    expect(empty.effectivePublication).toBeNull();
  });

  it("bind always creates a fresh token even for the same identity", () => {
    const gate = makeGate(() => null);
    const publication = makePublication();
    const first = bindSurfaceInteractionLease(publication, "legacy_projection", gate);
    const second = bindSurfaceInteractionLease(publication, "legacy_projection", gate);
    expect(first.token).not.toBe(second.token);
  });

  it("update preserves token on same-identity valid update and rejects stale token", () => {
    let current = bindSurfaceInteractionLease(makePublication({ label: "Plan A" }), "legacy_projection", makeGate(() => current));
    const staleToken = createSurfaceInteractionLeaseToken();
    const updated = updateSurfaceInteractionLease(current, current.token, makePublication({ label: "Plan B" }), makeGate(() => current));
    expect(updated?.token).toBe(current.token);
    expect(updated?.effectivePublication?.label).toBe("Plan B");
    expect(updateSurfaceInteractionLease(current, staleToken, makePublication(), makeGate(() => current))).toBeNull();
    current = updated!;
  });

  it("invalid same-identity update preserves token and bound identity but clears effective publication", () => {
    let current = bindSurfaceInteractionLease(makePublication(), "legacy_projection", makeGate(() => current));
    const identity = current.boundIdentity;
    const updated = updateSurfaceInteractionLease(current, current.token, { surfaceId: "" }, makeGate(() => current));
    expect(updated?.token).toBe(current.token);
    expect(updated?.boundIdentity).toEqual(identity);
    expect(updated?.effectivePublication).toBeNull();
    current = updated!;
    const recovered = updateSurfaceInteractionLease(current, current.token, makePublication(), makeGate(() => current));
    expect(recovered?.token).toBe(current.token);
    expect(recovered?.effectivePublication).not.toBeNull();
  });

  it("different-identity update fails closed under current lease", () => {
    let current = bindSurfaceInteractionLease(makePublication(), "legacy_projection", makeGate(() => current));
    const other = makePublication({
      identity: buildSurfaceInteractionIdentity({ surfaceId: "build", instanceParts: ["build"] }),
      surfaceId: "build",
    });
    const updated = updateSurfaceInteractionLease(current, current.token, other, makeGate(() => current));
    expect(updated?.effectivePublication).toBeNull();
    expect(updated?.boundIdentity?.surfaceId).toBe("plan");
  });

  it("lease-guarded callbacks reject stale token, removed, and replaced callbacks", () => {
    const original = vi.fn();
    const replacement = vi.fn();
    let current = bindSurfaceInteractionLease(makePublication({
      tools: [{
        id: "action",
        label: "Action",
        placement: { groupId: null, groupLabel: null, groupOrder: 0, itemOrder: 0 },
        availability: { status: "enabled" },
        activation: { kind: "command", invoke: original },
      }],
    }), "legacy_route", makeGate(() => current));
    const staleWrapped = current.effectivePublication!.tools[0]!.activation;
    expect(staleWrapped.kind).toBe("command");
    if (staleWrapped.kind !== "command") throw new Error("expected command activation");
    staleWrapped.invoke();
    expect(original).toHaveBeenCalledTimes(1);

    current = bindSurfaceInteractionLease(makePublication(), "legacy_route", makeGate(() => current));
    staleWrapped.invoke();
    expect(original).toHaveBeenCalledTimes(1);

    current = bindSurfaceInteractionLease(makePublication({
      tools: [{
        id: "action",
        label: "Action",
        placement: { groupId: null, groupLabel: null, groupOrder: 0, itemOrder: 0 },
        availability: { status: "enabled" },
        activation: { kind: "command", invoke: original },
      }],
    }), "legacy_route", makeGate(() => current));
    const removedWrapped = current.effectivePublication!.tools[0]!.activation;
    current = updateSurfaceInteractionLease(current, current.token, makePublication(), makeGate(() => current))!;
    if (removedWrapped.kind !== "command") throw new Error("expected command activation");
    removedWrapped.invoke();
    expect(original).toHaveBeenCalledTimes(1);

    current = bindSurfaceInteractionLease(makePublication({
      tools: [{
        id: "action",
        label: "Action",
        placement: { groupId: null, groupLabel: null, groupOrder: 0, itemOrder: 0 },
        availability: { status: "enabled" },
        activation: { kind: "command", invoke: replacement },
      }],
    }), "legacy_route", makeGate(() => current));
    const replacedWrapped = current.effectivePublication!.tools[0]!.activation;
    if (replacedWrapped.kind !== "command") throw new Error("expected command activation");
    replacedWrapped.invoke();
    expect(original).toHaveBeenCalledTimes(1);
    expect(replacement).toHaveBeenCalledTimes(1);
  });

  it("wrapPublicationCallbacks validates through SIH-01", () => {
    const gate = makeGate(() => null);
    const wrapped = wrapPublicationCallbacks(makePublication(), createSurfaceInteractionLeaseToken(), gate);
    expect(validateSurfaceInteractionPublication(wrapped).valid).toBe(true);
  });

});
