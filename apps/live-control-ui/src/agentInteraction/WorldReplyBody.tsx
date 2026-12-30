import {useLayoutEffect, useRef, type ReactNode} from "react";
import type {WorldReplyTiming} from "./worldReplyTiming";

export function WorldReplyBody({timing, completed, visible, content, children}: {
  timing?: WorldReplyTiming;
  completed: boolean;
  visible: boolean;
  content: string;
  children: ReactNode;
}) {
  const body = useRef<HTMLDivElement>(null);
  const showing = useRef(visible);
  const pending = useRef<(() => void) | undefined>(undefined);
  useLayoutEffect(() => {
    showing.current = visible;
    return () => {
      pending.current?.();
      pending.current = undefined;
    };
  }, [timing, completed, visible]);
  useLayoutEffect(() => {
    if (pending.current !== undefined || !timing || !showing.current || !content || timing.elapsed[completed ? "saved" : "first"] !== undefined) return;
    const node = body.current;
    if (document.hidden || !node?.textContent?.trim()) return;
    const release = () => {
      document.removeEventListener("visibilitychange", cancel);
      pending.current = undefined;
    };
    const cancel = () => {
      cancelAnimationFrame(frame);
      release();
    };
    const frame = requestAnimationFrame(() => {
      release();
      const viewport = node.closest(".world-conversation-history");
      if (!viewport || !node.isConnected || document.hidden) return;
      const bounds = viewport.getBoundingClientRect();
      const text = document.createRange();
      if (!text.getClientRects) return;
      const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
      let part;
      while ((part = walker.nextNode())) {
        if (!part.textContent?.trim()) continue;
        text.selectNodeContents(part);
        if (Array.from(text.getClientRects()).some(rect => rect.height > 0 && rect.width > 0
            && rect.bottom > Math.max(0, bounds.top) && rect.top < Math.min(innerHeight, bounds.bottom)
            && rect.right > Math.max(0, bounds.left) && rect.left < Math.min(innerWidth, bounds.right))) {
          timing.mark("first");
          if (completed) timing.mark("saved");
          break;
        }
      }
    });
    pending.current = cancel;
    document.addEventListener("visibilitychange", cancel);
  }, [timing, completed, content]);
  return <div ref={body} data-conversation-reply="">{children}</div>;
}
