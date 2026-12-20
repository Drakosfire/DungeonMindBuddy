import {createContext} from "react";

// Pages can open the dock without knowing who owns the conversation.
export const WorldDockControls=createContext<{expanded:boolean;setOpen:(open:boolean)=>void}|null>(null);
