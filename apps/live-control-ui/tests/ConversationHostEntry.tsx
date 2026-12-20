import type { ComponentProps } from "react";
import { BuddyApp as Application } from "../src/BuddyApp";
import { WorldConversationHost } from "../src/LocalWorkspace";

// Exercise the real App entry, authentication gate, router and selected World.
export function BuddyApp(props: ComponentProps<typeof Application>) {
  return <Application {...props} ConversationHost={WorldConversationHost} />;
}
