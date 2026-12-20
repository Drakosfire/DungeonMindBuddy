import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
  type RefObject,
} from "react";

type DocumentLauncher = { element: HTMLElement; surface: "plan" | "build" };

interface AskPluginSlotValue {
  launcherFocus: RefObject<"build" | "play" | null>;
  launcher: DocumentLauncher | null;
  registerLauncher: (launcher: DocumentLauncher) => () => void;
  menuHost: HTMLElement | null;
  setMenuHost: (element: HTMLElement | null) => void;
  hostElement: HTMLElement | null;
  setHostElement: (element: HTMLElement | null) => void;
  clearHostElement: (expected: HTMLElement) => void;
  askPluginPresent: boolean;
  setAskPluginPresent: (present: boolean) => void;
}

const AskPluginSlotContext = createContext<AskPluginSlotValue | null>(null);

export function AskPluginSlotProvider({ children }: { children: ReactNode }) {
  const launcherFocus = useRef<"build" | "play" | null>(null);
  const [menuHost, setMenuHost] = useState<HTMLElement | null>(null);
  const [hostElement, setHostElementState] = useState<HTMLElement | null>(null);
  const [askPluginPresent, setAskPluginPresent] = useState(false);
  const [launcher, setLauncher] = useState<DocumentLauncher | null>(null);
  const registerLauncher = useCallback((next: DocumentLauncher) => {
    setLauncher(next);
    return () => setLauncher(current => current === next ? null : current);
  }, []);

  const setHostElement = useCallback((element: HTMLElement | null) => {
    setHostElementState(element);
  }, []);

  const clearHostElement = useCallback((expected: HTMLElement) => {
    setHostElementState(current => current === expected ? null : current);
  }, []);

  const value = useMemo(
    () => ({
      launcher, registerLauncher, launcherFocus,
      menuHost, setMenuHost, hostElement,
      setHostElement, clearHostElement,
      askPluginPresent,
      setAskPluginPresent,
    }),
    [askPluginPresent, menuHost, hostElement, setHostElement, clearHostElement, launcher, registerLauncher],
  );

  return (
    <AskPluginSlotContext.Provider value={value}>{children}</AskPluginSlotContext.Provider>
  );
}

export function useAskPluginSlot(): AskPluginSlotValue {
  const value = useContext(AskPluginSlotContext);
  if (!value) {
    throw new Error("useAskPluginSlot requires AskPluginSlotProvider");
  }
  return value;
}

/** Optional for tests that render Ask without the app chrome host. */
export function useAskPluginSlotOptional(): AskPluginSlotValue | null {
  return useContext(AskPluginSlotContext);
}

export function useRegisterAskPluginPresence(present: boolean): void {
  const slot = useAskPluginSlotOptional();
  useEffect(() => {
    if (!slot || !present) return;
    slot.setAskPluginPresent(true);
    return () => slot.setAskPluginPresent(false);
  }, [present, slot]);
}

/** A departing host can release only the element it previously registered. */
export function useOwnedAskHostRef() {
  const {setHostElement, clearHostElement} = useAskPluginSlot();
  const owned = useRef<HTMLElement | null>(null);
  return useCallback((element: HTMLElement | null) => {
    if (element) {
      owned.current = element;
      setHostElement(element);
    } else if (owned.current) {
      clearHostElement(owned.current);
      owned.current = null;
    }
  }, [setHostElement, clearHostElement]);
}
