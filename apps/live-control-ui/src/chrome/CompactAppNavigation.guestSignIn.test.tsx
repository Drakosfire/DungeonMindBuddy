import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CompactAppNavigation } from "./CompactAppNavigation";

const state = vi.hoisted(() => ({ status: "signed_out", guestBuild: false }));
vi.mock("../auth/HostedAuthGate", async (importOriginal) => {
  const original = await importOriginal<typeof import("../auth/HostedAuthGate")>();
  return { ...original, useHostedAuthStatus: () => ({ status: state.status, subject: null, displayName: null }) };
});
vi.mock("../guestWorld/guestBuildSession", () => ({ guestBuildActive: () => state.guestBuild }));
vi.mock("../selectedWorld/SelectedWorldContext", () => ({ useSelectedWorld: () => ({ kind: "legacy" }) }));
vi.mock("../selectedWorld/WorldSelector", () => ({ WorldSelector: () => null }));
vi.mock("./AppChromeWorldGraphStatus", () => ({ AppChromeWorldGraphStatus: () => null }));

afterEach(() => { state.status = "signed_out"; state.guestBuild = false; vi.restoreAllMocks(); vi.unstubAllEnvs(); });

describe("guest header sign-in", () => {
  it("offers sign-in returning to Home without guest identifiers", () => {
    window.history.replaceState({}, "", "/build?world=guest-example&document=guest-document");
    render(<CompactAppNavigation activeRoute="build" localOnly />);
    expect(screen.getByRole("link", { name: "Sign in", exact: true })).toHaveAttribute("href", "/api/auth/login?return_to=%2F");
  });

  it("lets a guest cancel leaving an editing session", () => {
    state.guestBuild = true;
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    render(<CompactAppNavigation activeRoute="build" localOnly />);
    const click = new MouseEvent("click", { bubbles: true, cancelable: true });
    expect(screen.getByRole("link", { name: "Sign in", exact: true }).dispatchEvent(click)).toBe(false);
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining("won't be moved"));
  });

  it("allows sign-in after a guest acknowledges the warning", () => {
    state.guestBuild = true;
    vi.spyOn(window, "confirm").mockReturnValue(true);
    render(<CompactAppNavigation activeRoute="build" localOnly />);
    let wasPrevented = true;
    const stopNavigation = (event: MouseEvent) => { wasPrevented = event.defaultPrevented; event.preventDefault(); };
    document.addEventListener("click", stopNavigation, { once: true });
    fireEvent.click(screen.getByRole("link", { name: "Sign in", exact: true }));
    expect(wasPrevented).toBe(false);
  });

  it("warns when leaving interactive guest Graph", () => {
    vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    render(<CompactAppNavigation activeRoute="graph" localOnly />);
    const click = new MouseEvent("click", { bubbles: true, cancelable: true });
    expect(screen.getByRole("link", { name: "Sign in", exact: true }).dispatchEvent(click)).toBe(false);
    expect(confirm).toHaveBeenCalledOnce();
  });

  it.each(["authenticated", "local_operator"])("does not offer sign-in to %s", (status) => {
    state.status = status;
    render(<CompactAppNavigation activeRoute="build" localOnly />);
    expect(screen.queryByRole("link", { name: "Sign in", exact: true })).not.toBeInTheDocument();
  });
});
