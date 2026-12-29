import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEffect, useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { HostedAuthGate, useHostedAuthStatus } from "./HostedAuthGate";

function response(status: number, payload: Record<string, string>): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
  } as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  window.history.replaceState({}, "", "/");
});

describe("HostedAuthGate", () => {
  it.each([
    [401, "Sign in to DungeonMind", "Sign in with DungeonMind"],
    [503, "Sign-in status is unavailable", "Retry"],
  ] as const)("lets keyboard users skip navigation in the %s state", async (status, heading, action) => {
    window.history.replaceState({}, "", "/plan?panel=notes#section");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(status, {})));
    const user = userEvent.setup();
    render(<HostedAuthGate enabled><div>Protected</div></HostedAuthGate>);
    await screen.findByRole("heading", { name: heading });
    await user.tab();
    expect(screen.getByRole("link", { name: "Skip to content" })).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("main")).toHaveFocus();
    expect(window.location.pathname + window.location.search + window.location.hash).toBe("/plan?panel=notes#section");
    await user.tab();
    expect(screen.getByRole(status === 401 ? "link" : "button", { name: action })).toHaveFocus();
  });

  it("keeps the intended Buddy route in the sign-in link when signed out", async () => {
    window.history.replaceState({}, "", "/play/run-7?panel=history#turn-3");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(401, { status: "signed_out" })));

    render(
      <HostedAuthGate enabled>
        <div>Protected Buddy screen</div>
      </HostedAuthGate>,
    );

    const link = await screen.findByRole("link", { name: "Sign in with DungeonMind" });
    expect(link.getAttribute("href")).toBe(
      "/api/auth/login?return_to=%2Fplay%2Frun-7%3Fpanel%3Dhistory%23turn-3",
    );
    expect(screen.queryByText("Protected Buddy screen")).not.toBeInTheDocument();
    const navigation = screen.getByRole("navigation", { name: "Buddy navigation" });
    expect(within(navigation).getByRole("link", { name: "Home" })).toHaveAttribute("href", "/");
    expect(within(navigation).getByRole("link", { name: "Graph" })).toHaveAttribute("href", "/graph");
    expect(within(navigation).getByRole("link", { name: "Build" })).toHaveAttribute("href", "/build");
    expect(navigation.querySelector('[aria-current="page"]')).toBeNull();
  });

  it("marks the requested surface and emphasizes the creation workflow on the signed-out header", async () => {
    window.history.replaceState({}, "", "/plan?panel=notes");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(401, { status: "signed_out" })));
    render(<HostedAuthGate enabled><div>Protected</div></HostedAuthGate>);
    const navigation = await screen.findByRole("navigation", { name: "Buddy navigation" });
    expect(within(navigation).getByRole("link", { name: "Adventure" })).toHaveAttribute("aria-current", "page");
    for (const name of ["Build", "Adventure"]) expect(within(navigation).getByRole("link", { name })).toHaveClass("app-site-nav__primary");
    expect(within(navigation).getByRole("link", { name: "Graph" })).not.toHaveAttribute("aria-current");
    expect(within(navigation).getByRole("link", { name: /DungeonMind.net/ })).toHaveAttribute("href", "https://www.dungeonmind.net/");
  });

  it("permits signed-out children only when the caller marks the index playground exception", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(401, { status: "signed_out" })));

    render(<HostedAuthGate enabled allowSignedOutChildren><div>Separate playground</div></HostedAuthGate>);

    expect(await screen.findByText("Separate playground")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Sign in with DungeonMind" })).not.toBeInTheDocument();
  });

  it("keeps unknown session status blocked even when signed-out children are permitted", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(503, { status: "unavailable" })));

    render(<HostedAuthGate enabled allowSignedOutChildren><div>Separate playground</div></HostedAuthGate>);

    expect(await screen.findByText("Sign-in status is unavailable")).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Buddy navigation" })).toBeInTheDocument();
    expect(screen.queryByText("Separate playground")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Sign in with DungeonMind" })).not.toBeInTheDocument();
  });

  it("distinguishes a cancelled sign-in from a service outage", async () => {
    window.history.replaceState({}, "", "/play?auth_error=cancelled");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(401, { status: "signed_out" })));

    render(<HostedAuthGate enabled><div>Protected</div></HostedAuthGate>);

    expect(await screen.findByText(/Sign-in was cancelled/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign in with DungeonMind" }).getAttribute("href"))
      .toBe("/api/auth/login?return_to=%2Fplay");
  });

  it("offers retry while DMS session status is unavailable", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response(503, { status: "unavailable" }))
      .mockResolvedValueOnce(response(200, { status: "authenticated", subject: "owner-a" }));
    vi.stubGlobal("fetch", fetchMock);

    render(<HostedAuthGate enabled><div>Protected Buddy screen</div></HostedAuthGate>);

    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Protected Buddy screen")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("preserves the local operator experience", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(200, { status: "local_operator" })));

    render(<HostedAuthGate enabled><div>Local operator screen</div></HostedAuthGate>);

    expect(await screen.findByText("Local operator screen")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Sign in with DungeonMind" })).not.toBeInTheDocument();
  });

  it("unmounts sensitive children when an authenticated refresh becomes unavailable", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response(200, { status: "authenticated", subject: "owner-a" }))
      .mockResolvedValueOnce(response(503, { status: "unavailable" }));
    vi.stubGlobal("fetch", fetchMock);

    render(<HostedAuthGate enabled><div>Authenticated screen</div></HostedAuthGate>);
    expect(await screen.findByText("Authenticated screen")).toBeInTheDocument();
    fireEvent(window, new Event("focus"));

    expect(await screen.findByRole("heading", { name: "Sign-in status is unavailable" })).toBeInTheDocument();
    expect(screen.queryByText("Authenticated screen")).not.toBeInTheDocument();
  });

  it("returns to signed-out recovery when a focused tab discovers an expired session", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response(200, { status: "authenticated", subject: "owner-a" }))
      .mockResolvedValueOnce(response(401, { status: "signed_out" }));
    vi.stubGlobal("fetch", fetchMock);

    render(<HostedAuthGate enabled><div>Authenticated screen</div></HostedAuthGate>);
    expect(await screen.findByText("Authenticated screen")).toBeInTheDocument();
    fireEvent(window, new Event("focus"));

    await waitFor(() => expect(screen.getByRole("link", { name: "Sign in with DungeonMind" })).toBeInTheDocument());
    expect(screen.queryByText("Authenticated screen")).not.toBeInTheDocument();
  });

  it.each(["initially signed out", "authenticated then expired"])("stops idle checks once %s and resumes on focus", async scenario => {
    vi.useFakeTimers();
    const authenticated = response(200, { status: "authenticated", subject: "owner-a" });
    const signedOut = response(401, { status: "signed_out" });
    const expires = scenario === "authenticated then expired";
    let session = expires ? authenticated : signedOut;
    const fetchMock = vi.fn<typeof fetch>().mockImplementation(async () => session);
    vi.stubGlobal("fetch", fetchMock);
    const { unmount } = render(<HostedAuthGate enabled><div>Protected Buddy screen</div></HostedAuthGate>);

    try {
      await act(async () => vi.advanceTimersByTimeAsync(0));
      if (expires) {
        expect(screen.getByText("Protected Buddy screen")).toBeVisible();
        session = signedOut;
        await act(async () => vi.advanceTimersByTimeAsync(60_000));
      }
      const checksAtSignOut = expires ? 2 : 1;
      expect(screen.getByRole("heading", { name: "Sign in to DungeonMind" })).toBeVisible();
      expect(screen.queryByText("Protected Buddy screen")).not.toBeInTheDocument();
      expect(fetchMock).toHaveBeenCalledTimes(checksAtSignOut);
      await act(async () => vi.advanceTimersByTimeAsync(180_000));
      expect(fetchMock).toHaveBeenCalledTimes(checksAtSignOut);

      session = authenticated;
      await act(async () => { fireEvent(window, new Event("focus")); });
      expect(screen.getByText("Protected Buddy screen")).toBeVisible();
      expect(fetchMock).toHaveBeenCalledTimes(checksAtSignOut + 1);
      session = signedOut;
      await act(async () => vi.advanceTimersByTimeAsync(60_000));
      expect(screen.getByRole("heading", { name: "Sign in to DungeonMind" })).toBeVisible();
      expect(fetchMock).toHaveBeenCalledTimes(checksAtSignOut + 2);
    } finally {
      unmount();
      vi.useRealTimers();
    }
  });

  it("moves the periodic deadline after a completed focus check", async () => {
    vi.useFakeTimers();
    const authenticated = response(200, { status: "authenticated", subject: "owner-a" });
    const fetchMock = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(authenticated)
      .mockImplementationOnce(() => new Promise(resolve => window.setTimeout(() => resolve(authenticated), 250)))
      .mockResolvedValue(authenticated);
    vi.stubGlobal("fetch", fetchMock);
    const { unmount } = render(<HostedAuthGate enabled><div>Protected Buddy screen</div></HostedAuthGate>);

    try {
      await act(async () => vi.advanceTimersByTimeAsync(59_000));
      await act(async () => { fireEvent(window, new Event("focus")); });
      expect(fetchMock).toHaveBeenCalledTimes(2);
      await act(async () => vi.advanceTimersByTimeAsync(59_999));
      expect(fetchMock).toHaveBeenCalledTimes(2);
      expect(screen.getByText("Protected Buddy screen")).toBeInTheDocument();

      await act(async () => vi.advanceTimersByTimeAsync(1));
      expect(fetchMock).toHaveBeenCalledTimes(3);
    } finally {
      unmount();
      vi.useRealTimers();
    }
  });

  it.each(["pending", "unavailable"])("keeps the earlier deadline when a focus check is %s", async outcome => {
    vi.useFakeTimers();
    const authenticated = response(200, { status: "authenticated", subject: "owner-a" });
    let finishFocus: (value: Response) => void = () => {};
    const fetchMock = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(authenticated)
      .mockImplementationOnce(() => outcome === "pending"
        ? new Promise<Response>(resolve => { finishFocus = resolve; })
        : Promise.resolve(response(503, { status: "unavailable" })))
      .mockResolvedValueOnce(response(401, { status: "signed_out" }));
    vi.stubGlobal("fetch", fetchMock);
    const { unmount } = render(<HostedAuthGate enabled><div>Protected Buddy screen</div></HostedAuthGate>);

    try {
      await act(async () => vi.advanceTimersByTimeAsync(59_000));
      await act(async () => { fireEvent(window, new Event("focus")); });
      expect(fetchMock).toHaveBeenCalledTimes(2);
      await act(async () => vi.advanceTimersByTimeAsync(1_000));
      expect(fetchMock).toHaveBeenCalledTimes(3);
      expect(screen.getByRole("heading", { name: "Sign in to DungeonMind" })).toBeVisible();

      if (outcome === "pending") {
        expect(fetchMock.mock.calls[1][1]?.signal?.aborted).toBe(true);
        await act(async () => finishFocus(authenticated));
        expect(screen.queryByText("Protected Buddy screen")).not.toBeInTheDocument();
      }
    } finally {
      unmount();
      vi.useRealTimers();
    }
  });

  it("does not call the session endpoint in local development", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(<HostedAuthGate enabled={false}><div>Local screen</div></HostedAuthGate>);

    expect(screen.getByText("Local screen")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

function AccountState({ onUnmount }: { onUnmount?: () => void }) {
  const { subject } = useHostedAuthStatus();
  const [draft, setDraft] = useState("");
  useEffect(() => () => onUnmount?.(), [onUnmount]);
  return <><p>{subject}</p><input aria-label="Account draft" value={draft} onChange={event => setDraft(event.target.value)} /></>;
}

it("replaces the whole account subtree on subject change and preserves it for the same subject", async () => {
  const onUnmount = vi.fn();
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(response(200, { status: "authenticated", subject: "owner-a" }))
    .mockResolvedValueOnce(response(200, { status: "authenticated", subject: "owner-a" }))
    .mockResolvedValueOnce(response(200, { status: "authenticated", subject: "owner-b" }));
  vi.stubGlobal("fetch", fetchMock);
  render(<HostedAuthGate enabled><AccountState onUnmount={onUnmount} /></HostedAuthGate>);
  await screen.findByText("owner-a");
  fireEvent.change(screen.getByLabelText("Account draft"), { target: { value: "Private A draft" } });
  await act(async () => { fireEvent(window, new Event("focus")); });
  expect(screen.getByLabelText("Account draft")).toHaveValue("Private A draft");
  expect(onUnmount).not.toHaveBeenCalled();
  fireEvent(window, new Event("focus"));
  await screen.findByText("owner-b");
  expect(screen.getByLabelText("Account draft")).toHaveValue("");
  expect(onUnmount).toHaveBeenCalledTimes(1);
});

it.each([undefined, "", "   ", " owner-a ", 42, null])("rejects an authenticated session with invalid subject %s", async subject => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(200, { status: "authenticated", subject } as Record<string, string>)));
  render(<HostedAuthGate enabled><div>Private graph</div></HostedAuthGate>);
  await screen.findByText("Sign-in status is unavailable");
  expect(screen.queryByText("Private graph")).not.toBeInTheDocument();
});

it("cancels the old check and ignores its response after a newer sign-out", async () => {
  let resolveOld!: (value: Response) => void;
  const fetchMock = vi.fn<typeof fetch>()
    .mockReturnValueOnce(new Promise<Response>(resolve => { resolveOld = resolve; }))
    .mockResolvedValueOnce(response(401, { status: "signed_out" }));
  vi.stubGlobal("fetch", fetchMock);
  render(<HostedAuthGate enabled><div>Private graph</div></HostedAuthGate>);
  fireEvent(window, new Event("focus"));
  expect(fetchMock).toHaveBeenCalledTimes(2);
  expect(fetchMock.mock.calls[0][1]?.signal?.aborted ?? false).toBe(true);
  expect(fetchMock.mock.calls[1][1]?.signal?.aborted ?? true).toBe(false);
  await screen.findByRole("link", { name: "Sign in with DungeonMind" });
  await act(async () => resolveOld(response(200, { status: "authenticated", subject: "old-owner" })));
  expect(screen.queryByText("Private graph")).not.toBeInTheDocument();
});

it("cancels a pending session check and its timer when the gate unmounts", async () => {
  vi.useFakeTimers();
  try {
    const fetchMock = vi.fn<typeof fetch>().mockReturnValue(new Promise(() => {}));
    vi.stubGlobal("fetch", fetchMock);
    const { unmount } = render(<HostedAuthGate enabled><div>Private graph</div></HostedAuthGate>);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    unmount();

    expect(fetchMock.mock.calls[0][1]?.signal?.aborted).toBe(true);
    await act(async () => vi.advanceTimersByTimeAsync(60_000));
    expect(fetchMock).toHaveBeenCalledTimes(1);
  } finally {
    vi.useRealTimers();
  }
});

it("refreshes access without rerendering unchanged session consumers", async () => {
  const session = { status: "authenticated", subject: "owner", display_name: "Alex" };
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(response(200, session))
    .mockResolvedValueOnce(response(200, session))
    .mockResolvedValueOnce(response(200, { ...session, display_name: "Sam" }));
  vi.stubGlobal("fetch", fetchMock);
  const rendered = vi.fn();
  function Badge() {
    const { displayName } = useHostedAuthStatus();
    rendered(displayName);
    return <p>{displayName}</p>;
  }
  render(<HostedAuthGate enabled><Badge /></HostedAuthGate>);
  await screen.findByText("Alex");
  rendered.mockClear();
  await act(async () => { fireEvent(window, new Event("focus")); });
  expect(fetchMock).toHaveBeenCalledTimes(2);
  expect(rendered).not.toHaveBeenCalled();
  await act(async () => { fireEvent(window, new Event("focus")); });
  expect(screen.getByText("Sam")).toBeInTheDocument();
});
