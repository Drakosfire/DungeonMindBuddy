import {readFileSync} from "node:fs";
import {dirname, relative, resolve} from "node:path";
import ts from "typescript";
import {expect, it} from "vitest";

// The host may register work anywhere. Only the shared lifecycle creates the
// controller, recovers sends and posts personal World turns. Keep the old
// guest-only transport imports explicit.
const ui = "agentInteraction/";
const guestModule = "planSurface/components/WorldPlanAgentConversation";
const guest = guestModule+".tsx";
const owners: Record<string, Record<string, string[]>> = {
  [ui+"WorldConversationHost"]: {WorldConversationHost: ["BuddyApp.tsx"]},
  [ui+"WorldAgentConversation"]: {
    RegisteredWorldConversation: [ui+"WorldConversationHost.tsx"],
    BoundWorldConversation: [],
    WorldAgentConversation: ["LocalWorkspace.tsx"],
    WorldAgentConversationProvider: ["LocalWorkspace.tsx"],
  },
  [ui+"useConversationRequestOwner"]: {useConversationRequestOwner: [ui+"WorldAgentConversation.tsx",guest]},
  [ui+"WorldConversationSession"]: {WorldConversationSession: [ui+"WorldAgentConversation.tsx"]},
  [ui+"ConversationComposer"]: {ConversationComposer: [ui+"WorldConversationSession.tsx",ui+"ConversationWorldAccess.tsx"]},
  [ui+"recoveringConversation"]: {createRecoveringConversation: [ui+"WorldConversationSession.tsx"]},
  [ui+"conversationController"]: {createConversation: [ui+"recoveringConversation.ts"]},
  [ui+"conversationDelivery"]: {
    discussionTransport: [ui+"recoveringConversation.ts"], readDiscussion: [ui+"recoveringConversation.ts"],
  },
  [guestModule]: {WorldPlanAgentConversation: []},
  [ui+"useConversationRecovery"]: {useConversationRecovery: [guest]},
  [ui+"worldQuestionDelivery"]: {
    deliverWorldQuestion: [guest], recoverWorldQuestion: [ui+"useConversationRecovery.ts"],
  },
  [ui+"turnDelivery"]: {
    observeTurnDelivery: [ui+"worldQuestionDelivery.ts"], recoverSavedDelivery: [ui+"useConversationRecovery.ts"],
  },
  "api/worldTurnApi": {
    postSavedDiscussion: [ui+"conversationDelivery.ts"],
    postWorldQuestion: [ui+"worldQuestionDelivery.ts"],
    continueWorldTurn: [ui+"turnDelivery.ts"],
    postWorldPlanAgentTurn: [guest],
    postWorldPlayAgentTurn: [guest],
    postWorldBuildAgentTurn: [guest],
  },
};
const endpoint = "/api/live/agent/turn";
const endpointOwners = ["api/worldTurnApi.ts","api/liveTransport.ts","guestWorld/guestBuildSession.ts"];
const root = resolve("src");
const names = Object.keys(owners).map(key=>key.split("/").pop()!);

function violations(file:string, code:string) {
  const errors:string[] = [];
  // Parse only candidate modules. The production TS project also includes ordinary pages.
  if (!names.some(name=>code.includes(name)) && !code.includes(endpoint)) return errors;
  const source=ts.createSourceFile(file,code,ts.ScriptTarget.Latest,true);
  function reject(node:ts.Node, value:string) {
    const line=source.getLineAndCharacterOfPosition(node.getStart(source)).line+1;
    errors.push(`${file}:${line} cannot own ${value}`);
  }
  function visit(node:ts.Node):void {
    if (!ts.isStringLiteralLike(node)) return ts.forEachChild(node,visit);
    if (node.text.split(/[?#]/,1)[0]===endpoint && !endpointOwners.includes(file)) reject(node,endpoint);
    if (!names.some(name=>node.text.includes(name))) return;
    const path=node.text.replace(/[?#].*$/,"").replace(/\.[jt]sx?$/,"");
    const target=path.startsWith("/src/") ? path.slice(5)
      : relative(root,resolve(root,dirname(file),path)).replaceAll("\\","/");
    if (!Object.hasOwn(owners,target)) return;
    const parent=node.parent;
    if (target===guestModule && file===ui+"WorldAgentConversation.tsx"
        && ts.isCallExpression(parent) && parent.expression.kind===ts.SyntaxKind.ImportKeyword) return;
    if (ts.isImportDeclaration(parent) || ts.isExportDeclaration(parent)) {
      const importing=ts.isImportDeclaration(parent);
      if (importing ? parent.importClause?.isTypeOnly : parent.isTypeOnly) return;
      const bindings=importing ? parent.importClause?.namedBindings : parent.exportClause;
      if (bindings && (ts.isNamedImports(bindings) || ts.isNamedExports(bindings))) {
        for (const item of bindings.elements) {
          const name=(item.propertyName??item.name).text;
          const allowed=Object.hasOwn(owners[target],name) ? owners[target][name] : undefined;
          if (!item.isTypeOnly && allowed && !allowed.includes(file)) reject(item,name);
        }
        return;
      }
    } else if (!ts.isExternalModuleReference(parent) && !(ts.isCallExpression(parent)
        && (parent.expression.kind===ts.SyntaxKind.ImportKeyword || parent.expression.getText(source)==="require"))) return;
    // A namespace, lazy module or star export also exposes protected functions.
    reject(node,target);
  }
  visit(source);
  return errors;
}

it("keeps World intake and delivery in their shared owners across the production UI",()=>{
  const config=ts.readConfigFile("tsconfig.app.json",ts.sys.readFile);
  expect(config.error).toBeUndefined();
  const app=ts.parseJsonConfigFileContent(config.config,ts.sys,process.cwd());
  expect(app.errors).toEqual([]);
  const files=app.fileNames.map(path=>relative(root,path).replaceAll("\\","/"));
  expect(files).toContain("BuddyApp.tsx");
  expect(files).toContain(ui+"WorldConversationSession.tsx");
  expect(files.flatMap(file=>violations(file,readFileSync(resolve(root,file),"utf8")))).toEqual([]);
});

it("permits workspace registration and type references without granting a second sender",()=>{
  expect(violations("atlas/page.tsx",`
    import {usePublishWorldBuildConversation} from "../agentInteraction/WorldAgentConversation";
    import {registerWorkspace,type WorkspaceBinding} from "../agentInteraction/WorldConversationSession";
    import type {WorldPlanAgentConversationProps} from "../planSurface/components/WorldPlanAgentConversation";
    import type {createConversation} from "../agentInteraction/conversationController";
  `)).toEqual([]);
});

it.each([
  'import {postSavedDiscussion as ask} from "../api/worldTurnApi";',
  'import {createConversation} from "../agentInteraction/conversationController";',
  'export {discussionTransport as send} from "../agentInteraction/conversationDelivery";',
  'export * from "../agentInteraction/recoveringConversation";',
  'import * as turns from "../api/worldTurnApi";',
  'void import("../api/worldTurnApi.ts");',
  'import {WorldConversationSession as SecondDock} from "../agentInteraction/WorldConversationSession";',
  'import {ConversationComposer} from "../agentInteraction/ConversationComposer";',
  'import {postWorldPlanAgentTurn} from "../api/worldTurnApi";',
  'import {BoundWorldConversation} from "../agentInteraction/WorldAgentConversation";',
  'import {WorldConversationHost} from "../agentInteraction/WorldConversationHost";',
  'import {useConversationRequestOwner} from "../agentInteraction/useConversationRequestOwner";',
  'import {deliverWorldQuestion} from "../agentInteraction/worldQuestionDelivery";',
  'import {useConversationRecovery} from "../agentInteraction/useConversationRecovery";',
  'import {WorldPlanAgentConversation} from "../planSurface/components/WorldPlanAgentConversation";',
  'void import("../planSurface/components/WorldPlanAgentConversation");',
  'fetch("/api/live/agent/turn");',
])("rejects a second dispatch path in a new page: %s",code=>{
  expect(violations("atlas/page.tsx",code)).toHaveLength(1);
});
