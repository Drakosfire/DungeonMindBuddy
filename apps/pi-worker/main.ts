import { runAgentLoop, type AgentTool } from "@earendil-works/pi-agent-core";
import { createAssistantMessageEventStream, type AssistantMessage, type Message } from "@earendil-works/pi-ai";
import { str, obj, oneOf, tuple, lit } from "@earendil-works/pi-schema";
import { createHash } from "node:crypto";

// One host lease at a time. The host discards the process on broken framing,
// unexpected EOF, timeout or loss of its claim. Never log conversation bytes.
const limit = 1024 * 1024;
const decoder = new TextDecoder("utf-8", { fatal: true });
async function* frames() {
  const frame = Buffer.allocUnsafe(limit);
  let size = 0;
  for await (const chunk of process.stdin) {
    let start = 0;
    while (start < chunk.length) {
      const end = chunk.indexOf(10, start);
      const until = end < 0 ? chunk.length : end;
      if (size + until - start > limit) throw Error();
      size += chunk.copy(frame, size, start, until);
      if (end < 0) break;
      const input: unknown = JSON.parse(decoder.decode(frame.subarray(0, size)));
      frame.fill(0, 0, size);
      size = 0;
      yield input;
      start = end + 1;
    }
  }
  if (size) throw Error();
}

function fields(value: unknown, ...keys: string[]): asserts value is Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)
      || Object.keys(value).length !== keys.length || keys.some(k => !Object.hasOwn(value, k))) throw Error();
}

function validDetail(value: unknown): value is string {
  return typeof value === "string" && !!value.trim()
    && !value.includes("\0") && [...value].length <= 320;
}

// Pi's transport is local. Only Buddy meters and authorizes real model calls.
const cost = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 };
const model = { id: "world", name: "World", api: "buddy", provider: "host",
  baseUrl: "", reasoning: false, input: ["text"] as ["text"], cost, contextWindow: limit, maxTokens: limit };
function assistant(content: AssistantMessage["content"], stopReason: "stop" | "toolUse"): AssistantMessage {
  return { role: "assistant", content, stopReason, model: model.id, provider: model.provider, api: model.api,
    timestamp: 0, usage: { ...cost, totalTokens: 0, cost: { ...cost, total: 0 } } };
}

const input = frames();
let sequence = 0;
function emit(event: string, digest?: string, input?: unknown) {
  process.stdout.write(JSON.stringify({ event, sequence: ++sequence, digest, input }) + "\n");
}
class Cancelled extends Error {}
class HostFailure extends Error {}

function textEntries(messages: Message[]) {
  return messages.map(m => {
    if (m.role === "user" && typeof m.content === "string") return {role:m.role, content:m.content};
    if (m.role === "assistant" && m.content.length === 1 && m.content[0].type === "text")
      return {role:m.role, content:m.content[0].text};
    throw Error();
  });
}

// Host fields are canonical JSON fragments. Keep evidence bytes (including
// numeric precision) intact, and never interpret an excerpt as a message.
function withField(parts: unknown, name: string, value: unknown) {
  if (!parts || typeof parts !== "object" || Array.isArray(parts) || Object.hasOwn(parts, name)
      || Object.values(parts).some(v => typeof v !== "string")) throw Error();
  const all: Record<string, string> = {...parts, [name]: JSON.stringify(value)};
  return "{" + Object.keys(all).sort().map(k => JSON.stringify(k) + ":" + all[k]).join(",") + "}";
}

function writerMessages(messages: Message[], material: unknown): Message[] {
  fields(material, "work", "rules", "evidence");
  if (typeof material.rules !== "string") throw Error();
  const dialogue = textEntries(messages);
  const question = dialogue.pop();
  if (question?.role !== "user") throw Error();
  // Preserve the existing World provider schema and attribution.
  const history = dialogue.map(({role, content}) => ({content, role}));
  return [
    withField(material.work, "dialogue_reference", history),
    material.rules,
    withField(material.evidence, "user_question", question.content),
  ].map(content => ({role: "user", content, timestamp: 0}));
}

async function invoke(start: unknown) {
  const named = !!start && typeof start === "object" && "offer" in start;
  const chained = named && "nextOffer" in start;
  const world = !!start && typeof start === "object" && "menu" in start;
  const registered = world && "reads" in start;
  const proposalsOffered = registered && "proposals" in start;
  const actionsOffered = world && (registered || "document" in start) && "actions" in start;
  const responsesOffered = registered && "responses" in start;
  const bound = registered && "session" in start;
  const revisionOffered = registered && "objective" in start;
  const document = world && "document" in start;
  const resumed = !!start && typeof start === "object" && "resume" in start;
  const domainFirst = registered && "domain" in start;
  fields(start, "phase", "messages", ...(domainFirst ? ["domain"] : []), ...(document ? ["document"] : []), ...(bound ? ["session"] : []), ...(resumed ? ["resume"] : []), ...(responsesOffered ? ["responses"] : []),
    ...(revisionOffered ? ["objective"] : []), ...(actionsOffered ? ["actions"] : []), ...(proposalsOffered ? ["proposals"] : []), ...(registered ? ["reads"] : []), ...(world ? ["menu"] : []), ...(named ? ["offer"] : []), ...(chained ? ["nextOffer"] : []));
  if (domainFirst && start.domain !== "v1") throw Error();
  if (Number(world) + Number(resumed) + Number(named) !== 1
      || start.phase !== (document ? "document" : world ? "world" : resumed ? "resume" : "decide")) throw Error();
  if (!Array.isArray(start.messages) || !start.messages.length || (!resumed && !bound && !document && !(start.messages.length % 2))) throw Error();
  const last = start.messages.length - 1;
  const prompts: Message[] = start.messages.map((entry, index) => {
    fields(entry, "role", "content");
    // Historical grants may retain an incomplete exchange. Bind the exact speaker
    // sequence without synthesizing a partner or weakening a fresh opening.
    if (typeof entry.content !== "string" || (resumed || bound || document
        ? entry.role !== "user" && (entry.role !== "assistant" || index === last)
        : entry.role !== (index % 2 ? "assistant" : "user"))) throw Error();
    return entry.role === "user" ? { role: "user", content: entry.content, timestamp: 0 }
      : assistant([{ type: "text", text: entry.content }], "stop");
  });
  const controller = new AbortController();
  async function ask(event: string, digest?: string, projection?: unknown) {
    controller.signal.throwIfAborted();
    emit(event, digest, projection);
    const { value } = await input.next();
    fields(value, "sequence", "result");
    if (value.sequence !== sequence) throw Error();
    if (value.result === "cancel") throw new Cancelled();
    if (value.result === "failed") throw new HostFailure();
    return value.result;
  }

  const digestOf = (value: unknown) =>
    createHash("sha256").update(JSON.stringify(value)).digest("hex");

  let next: AgentTool | undefined;
  let activeAction: {work:string|null, owner:string} | undefined;
  function checkReceipt(receipt: unknown): asserts receipt is {owner:string, outcome:string} {
    fields(receipt, "owner", "outcome");
    if (!activeAction || receipt.owner !== activeAction.owner || typeof receipt.outcome !== "string"
        || !["committed", "declined", "question"].includes(receipt.outcome)
        || (activeAction.work === "preview_" + activeAction.owner && receipt.outcome === "committed")) throw Error();
  }
  // The host supplies the finite signature for this decision. Pi validates
  // the selected aliases before the host checks the canonical call digest.
  let continuation: AgentTool[] | undefined;
  let evidence: unknown;
  function offeredTool(offer: unknown): AgentTool {
    fields(offer, "name", "description", "choices");
    const { name, description, choices } = offer;
    if (typeof name !== "string" || typeof description !== "string"
      || !choices || typeof choices !== "object" || Array.isArray(choices)) throw Error();
    const properties = Object.entries(choices).map(([field, values]) => {
      if (!Array.isArray(values) || !values.length || values.some(v => typeof v !== "string")) throw Error();
      if (name === "ask_user" && field === "choices") return [field, tuple(values.map(v => lit(v)))];
      return [field, oneOf(values)];
    });
    if (!properties.length) throw Error();
    return {
      name, label: name, description, parameters: obj(Object.fromEntries(properties)), replay: "never",
      async execute(_, args) {
        try {
          const result = await ask("invoke", digestOf([name, args]));
          if (result && typeof result === "object" && Object.hasOwn(result, "offers")) {
            fields(result, "outcome", "observation", "offers");
            if (result.outcome !== "observed" || !Array.isArray(result.offers)
              || !result.offers.length || !result.observation || typeof result.observation !== "object"
              || next) throw Error();
            continuation = result.offers.map(offeredTool);
            if (new Set(continuation.map(t => t.name)).size !== continuation.length) throw Error();
            evidence = [result.observation, result.offers];
            return { content: [{ type: "text", text: JSON.stringify(result.observation) }], details: result.observation };
          }
          if (world && result && typeof result === "object" && "owner" in result) {
            checkReceipt(result);
            return {content:[{type:"text", text:result.outcome}], details:result};
          }
          fields(result, "outcome", ...(next && result && typeof result === "object" && "advance" in result ? ["advance"] : []));
          if (typeof result.outcome !== "string") throw Error();
          if ("advance" in result) {
            if (result.advance !== true || result.outcome !== "committed" || !next) throw Error();
            continuation = [next];
            next = undefined;
          }
          if (world && !continuation) throw Error();
          return { content: [{ type: "text", text: result.outcome }], details: result };
        } catch (error) {
          controller.abort(error);
          throw error;
        }
      },
    };
  }

  {
    const menu = world ? start.menu : ["discuss"];
    if (!Array.isArray(menu) || (!document && !menu.includes("discuss")) || !menu.length || menu.some(k => typeof k !== "string" || !k)
        || new Set(menu).size !== menu.length) throw Error();
    const reads = registered ? start.reads : [];
    const supported = ["read_source", "read_saved_work", "read_saved_work_and_source",
      "read_current_draft", "read_draft_and_source"];
    if (!Array.isArray(reads) || new Set(reads).size !== reads.length ||
        reads.some(k => !supported.includes(k) || !menu.includes(k))) throw Error();

    const proposals = proposalsOffered ? start.proposals : [];
    if (!Array.isArray(proposals) || proposals.some(p => {
      fields(p, "name", "source");
      return typeof p.name !== "string" || !menu.includes(p.name) || p.name === "discuss"
        || reads.includes(p.name) || typeof p.source !== "boolean" || (p.source && !reads.includes("read_source"));
    }) || new Set(proposals.map(p => p.name)).size !== proposals.length) throw Error();
    const actions = actionsOffered ? start.actions : [];
    if (!Array.isArray(actions) || actions.some(a => {
      fields(a, "work", "owner");
      return typeof a.owner !== "string" || !/^[a-z][a-z0-9_]*$/.test(a.owner)
        || (a.work !== null && (typeof a.work !== "string" || !menu.includes(a.work)
          || (a.work !== a.owner && a.work !== "preview_" + a.owner)
          || a.work === "discuss" || reads.includes(a.work) || proposals.some(p => p.name === a.work)));
    }) || new Set(actions.map(a => a.work)).size !== actions.length) throw Error();
    const responses = responsesOffered ? start.responses : [];
    if (!Array.isArray(responses) || new Set(responses).size !== responses.length ||
        responses.some(r => !menu.includes(r) || r === "discuss" || reads.includes(r)
          || proposals.some(p => p.name === r) || actions.some(a => a.work === r))) throw Error();
    if (document && (!actionsOffered || registered || typeof start.document !== "string" || !/^[a-f0-9]{64}$/.test(start.document))) throw Error();
    if (bound && (proposalsOffered || typeof start.session !== "string" || !/^[a-f0-9]{64}$/.test(start.session))) throw Error();
    if (revisionOffered && (typeof start.objective !== "string" || !/^[a-f0-9]{64}$/.test(start.objective))) throw Error();
    const initial = (messages: unknown) => [messages, menu, ...(registered ? [reads] : []),
      ...(proposalsOffered ? [proposals] : []), ...(actionsOffered ? [actions] : []),
      ...(responsesOffered ? [responses] : []), ...(revisionOffered ? [start.objective] : []), ...(bound ? [start.session] : []), ...(document ? [start.document] : [])];
    let binding = "";
    let stage: "opening" | "catalog" | "target" | "arguments" | "choose" | "place" | "reply" | "inventory" | "revision" | "revision_write" | "revision_reassess" | "done" = "opening";
    let terminalText: string | undefined;
    const canRead = () => stage === "reply" && allowed.includes("read_source");
    const seen = new Set<string>();
    let reviews = 0;
    const maxReviews = 2;
    let settledBatch = false;
    let sourceScope = false;
    let firstOffer = false;
    type Observation = {observation: string, offers: string[]};
    const usedCalls = new Set<string>();
    let pendingRead: {id:string, detail:string} | undefined;
    function acceptRead(result: unknown) {
      fields(result, "call_id", "name", "arguments");
      const id = result.call_id;
      if (typeof id !== "string" || !id.trim() || id !== id.trim() || /^\d+$/.test(id)
          || usedCalls.has(id) || pendingRead || result.name !== "read_source"
          || typeof result.arguments !== "string") throw Error();
      const parsed: unknown = JSON.parse(result.arguments);
      fields(parsed, "detail");
      if (!validDetail(parsed.detail)) throw Error();
      usedCalls.add(id);
      pendingRead = {id, detail:parsed.detail};
      return {id, name:result.name, parsed};
    }
    function readTool(name: string, request = false): AgentTool {
      return {
        name, label: name, description: "Execute only the bound, authorized read batch.",
        parameters: request ? obj({detail:str()}) : obj({}), replay: "never",
        async execute(id, args) {
          try {
            if (request) {
              fields(args, "detail");
              if (!pendingRead || pendingRead.id !== id || pendingRead.detail !== args.detail) throw Error();
              pendingRead = undefined;
            }
            const result = await ask("read", binding);
            if (resumed || document) return {content:[],details:result};
            fields(result, "observation", "offers");
            const {observation, offers} = result;
            if (typeof observation !== "string" || !observation || !Array.isArray(offers)) throw Error();
            const review = JSON.stringify(offers) === '["read_source","clarify","finish"]';
            if (review ? (!sourceScope || !settledBatch || reviews >= maxReviews) :
                offers.length === 1 || (offers.length && !offers.includes("finish_retrieval"))
                || offers.some(k => !["discover_more", "select_candidates", "finish_retrieval"].includes(k))
                || new Set(offers).size !== offers.length) throw Error();
            // The host owns the durable read budget and closes an exhausted
            // ballot with no offers. Never schedule the same live ballot twice.
            const key = digestOf([observation, [...offers].sort()]);
            if (offers.length && seen.has(key)) throw Error();
            seen.add(key);
            return {content: [{type:"text", text:observation}], details: result};
          } catch (error) {
            controller.abort(error);
            throw error;
          }
        },
      };
    }
    // The settled opening is the only source of placement authority. The
    // editor and the reservation stay with the host even after a successful call.
    let pendingProposal = false;
    const placement: AgentTool = {
      name: "place_proposal", label: "Proposal target", replay: "never",
      description: "Resolve the submitted target for the selected suggestion.", parameters: obj({}),
      async execute() {
        if (!pendingProposal) throw Error();
        try {
          const result = await ask("place", binding);
          fields(result, "bound");
          if (typeof result.bound !== "boolean") throw Error();
          return {content:[{type:"text", text:JSON.stringify(result)}], details:result};
        } catch (error) {
          controller.abort(error);
          throw error;
        }
      },
    };
    const actionName = (tool: {work:string|null, owner:string}) => tool.work ?? "answer_" + tool.owner;
    let offerDigest = "";
    let activeTools: AgentTool[] = [];
    function actionTool(tool: {work:string|null, owner:string}): AgentTool {
      const name = actionName(tool);
      return {
        name, label:name, parameters:obj({}), replay:"never",
        description:"Execute only the admitted operation on its original target.",
        async execute() {
          try {
            if (tool !== activeAction) throw Error();
            const receipt = await ask("action", binding);
            if (receipt && typeof receipt === "object" && Object.hasOwn(receipt, "offer")) {
              fields(receipt, "owner", "offer", "nextOffer");
              if (receipt.owner !== tool.owner) throw Error();
              continuation = [offeredTool(receipt.offer)];
              if (receipt.nextOffer !== null) {
                if (tool.work === "preview_" + tool.owner) throw Error();
                next = offeredTool(receipt.nextOffer);
                if (next.name === continuation[0].name) throw Error();
              }
              offerDigest = digestOf([binding, receipt]);
              return {content:[],details:receipt};
            }
            checkReceipt(receipt);
            return {content:[{type:"text",text:receipt.outcome}], details:receipt};
          } catch (error) {
            controller.abort(error);
            throw error;
          }
        },
      };
    }
    let revising = false;
    const resolveRevision: AgentTool = {
      name:"resolve_revision", label:"Resolve the retained revision", replay:"never",
      parameters:obj({}), description:"Resolve only the original objective against its admitted evidence.",
      async execute() {
        try {
          if (!revising) throw Error();
          const resolution = await ask("revision", binding);
          if (resolution !== "replayed") {
            fields(resolution, "selection");
            if (typeof resolution.selection !== "string" || !/^[a-f0-9]{64}$/.test(resolution.selection)) throw Error();
          }
          return {content:[],details:resolution};
        } catch (error) {
          controller.abort(error);
          throw error;
        }
      },
    };
    const withDialogue = registered && prompts.length > 1;
    // A frozen attempt exposes only its outstanding ballot or revision.
    // A closed grant cannot supply a replacement opening or fresh permissions.
    let allowed: string[] = [];
    function resumeTools(result: unknown, finished = false): AgentTool[] {
      fields(result, "offers", "basis", "objective");
      const {offers, basis, objective} = result;
      const valid = (value: unknown) => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
      if (!Array.isArray(offers) || offers.length === 1 || (finished && offers.length > 0)
          || offers.some(o => !["select_candidates","discover_more","finish_retrieval"].includes(o))
          || new Set(offers).size !== offers.length || (objective !== null && !valid(objective))
          || (offers.length ? (!valid(basis) || objective !== null) : basis !== null)) throw Error();
      if (basis !== null) {
        if (seen.has(basis as string)) throw Error();
        seen.add(basis as string);
      }
      allowed = offers;
      revising = objective !== null;
      stage = revising ? "revision" : offers.length ? "choose" : "revision_write";
      return revising ? [resolveRevision] : offers.map(k => readTool(k));
    }
    // A work-bound request has a different opening catalog from a World
    // discussion. An authorized document tool may return a settled receipt
    // or a fresh set of scoped read grants, never another opening.
    const documentTools: AgentTool[] = document ? menu
      .filter(work => !actions.some(a => a.work === work))
      .map(work => ({
        name:"document_" + work, label:work, description:"Resolve the selected work on its admitted document.",
        parameters:obj({}), replay:"never" as const,
        async execute() {
          try {
            const result = await ask("document_work", binding);
            return {content:[],details:result};
          } catch (error) {
            controller.abort(error);
            throw error;
          }
        },
      })) : [];
    // Retained Build receipts expose either an unanswered Jev ballot, a batch
    // of admitted read IDs, or a terminal evidence disposition. A terminal can
    // only reduce the evidence further (writer selection) before delivery.
    let catalogCall: string | undefined;
    let catalogClosed = false;
    const acquired = new Set<string>();
    function catalogTools(result: unknown): AgentTool[] {
      fields(result, "catalog", "basis");
      const {catalog, basis} = result;
      if (typeof basis !== "string" || !/^[a-f0-9]{64}$/.test(basis) || seen.has(basis)
          || !Array.isArray(catalog) || catalog.length !== 2) throw Error();
      seen.add(basis);
      const [kind, ids] = catalog;
      if (typeof kind !== "string" || !Array.isArray(ids) || ids.some(id => typeof id !== "string" || !id)
          || new Set(ids).size !== ids.length) throw Error();
      if (["provisionally_supported","insufficient_evidence","unresolved_conflict"].includes(kind)) {
        if (catalogClosed) throw Error();
        catalogClosed = true;
        catalogCall = "catalog_material";
      } else if (kind === "acquire") {
        if (catalogClosed || !ids.length || ids.some(id => acquired.has(id))) throw Error();
        for (const id of ids) acquired.add(id);
        catalogCall = "catalog_read";
      } else {
        if (!ids.length || !(catalogClosed ? kind === "writer_selection" && catalogCall === "catalog_material"
            : ["assess","navigate","coverage","retention"].includes(kind))) throw Error();
        catalogCall = "catalog_vote";
      }
      const name = catalogCall;
      stage = "catalog";
      return [{
        name, label:kind, description:"Resolve this exact retained Build grant.", replay:"never",
        parameters:obj({}),
        async execute() {
          try {
            return {content:[], details:await ask(name, binding)};
          } catch (error) {
            controller.abort(error);
            throw error;
          }
        },
      }];
    }
    const placementResult: AgentTool = {
      name:"resolve_document_target", label:"Document target", replay:"never",
      parameters:obj({}), description:"Resolve the exact document location without granting another operation.",
      async execute() {
        try {
          const result = await ask("document_place", binding);
          return {content:[],details:result};
        } catch (error) {
          controller.abort(error);
          throw error;
        }
      },
    };
    const pairs = textEntries(prompts).map(m => [m.role, m.content]);
    const initialTools = resumed ? resumeTools(start.resume) : reads.map(k => readTool(k));
    if (resumed) binding = digestOf([pairs, start.resume]);
    if (named) {
      activeTools = [offeredTool(start.offer)];
      next = chained ? offeredTool(start.nextOffer) : undefined;
      if (next?.name === activeTools[0].name) throw Error();
      offerDigest = digestOf(pairs);
      stage = "arguments";
      initialTools.push(...activeTools);
    }
    if (revisionOffered) initialTools.push(resolveRevision);
    if (proposals.length) initialTools.push(placement);
    initialTools.push(...actions.map(actionTool), ...documentTools);
    if (new Set(initialTools.map(t => t.name)).size !== initialTools.length) throw Error();
    await runAgentLoop(prompts, { messages: [], tools: initialTools }, {
      model, toolExecution: "sequential",
      prepareNextTurn: async ({context, toolResults}) => {
        if ((named || activeAction) && continuation) {
          stage = "arguments";
          activeTools = continuation;
          continuation = undefined;
          return {context:{...context,tools:activeTools}};
        }
        allowed = [];
        if (toolResults[0]?.toolName === resolveRevision.name) {
          binding = digestOf([binding, toolResults[0].details]);
          stage = "revision_write";
        } else if (toolResults[0]?.toolName === placement.name) {
          if (!pendingProposal) throw Error();
          pendingProposal = false;
          binding = digestOf([binding, toolResults[0].details]);
          stage = "reply";
        } else if (toolResults.length) {
          const result = toolResults[0].details as Observation;
          binding = digestOf([binding, result]);
          if (document && (documentTools.some(t => t.name === toolResults[0].toolName)
              || toolResults[0].toolName === catalogCall)
              && result && typeof result === "object" && "catalog" in result)
            return {context:{...context, tools:catalogTools(result)}};
          if (catalogCall && (!catalogClosed || !result || typeof result !== "object"
              || !("offers" in result) || !Array.isArray(result.offers) || result.offers.length
              || !("objective" in result) || result.objective !== null)) throw Error();
          if (document && documentTools.some(t => t.name === toolResults[0].toolName)
              && result && typeof result === "object" && "target" in result && "basis" in result) {
            fields(result, "target", "basis");
            if (typeof result.basis !== "string" || !/^[a-f0-9]{64}$/.test(result.basis)
                || !Array.isArray(result.target) || new Set(result.target).size !== result.target.length
                || result.target.some(k => !["select_candidates","discover_more","finish_retrieval"].includes(k))) throw Error();
            if (seen.has(result.basis)) throw Error();
            seen.add(result.basis);
            stage = "target";
            allowed = result.target;
            return {context:{...context, tools:[placementResult, ...allowed.map(k => readTool(k))]}};
          }
          if (resumed || document) return {context:{...context, tools:resumeTools(result, toolResults[0].toolName === "finish_retrieval")}};
          allowed = result.offers;
          settledBatch = false;
          stage = allowed.length && !allowed.includes("read_source") ? "choose" : "reply";
        }
        if (stage === "reply" && pendingProposal) stage = "place";
        if (stage === "reply" && revising) stage = "revision";
        const tools = stage === "revision" ? [resolveRevision] : stage === "place" ? [placement] : (firstOffer || canRead()) ? [readTool("read_source", true)]
          : allowed.filter(k => k !== "finish_retrieval").map(k => readTool(k));
        return {context: {...context, tools}};
      },
      // A review receives the latest authorized snapshot, including any
      // retained earlier reads. Never promote a tool result to a speaker.
      transformContext: async messages => {
        const turns = messages.filter(m => m.role !== "system");
        const prefix = turns.slice(0, prompts.length);
        if (!canRead()) return prefix;
        const observation = turns.at(-1);
        if (observation?.role !== "toolResult" || observation.isError ||
            observation.toolName !== "select_candidates") throw Error();
        return [...prefix, observation];
      },
      convertToLlm: async messages => stage === "reply" && !bound && !canRead()
        ? writerMessages(messages, await ask("context", binding)) : messages,
      finishTurn: async ({message, toolResults}) => {
        controller.signal.throwIfAborted();
        if (message.stopReason === "toolUse") {
          if (toolResults.length !== 1 || toolResults[0].isError || !toolResults[0].details) throw Error();
          if (toolResults[0].toolName === resolveRevision.name && toolResults[0].details === "replayed") {
            stage = "done";
            return {action:"end"};
          }
          if (document && documentTools.some(t => t.name === toolResults[0].toolName)
              && ["question","committed","declined","replayed"].includes(toolResults[0].details as string)) {
            stage = "done";
            return {action:"end"};
          }
          if (named || activeAction) {
            if (!named && activeAction && stage !== "arguments" && toolResults[0].toolName !== actionName(activeAction)) throw Error();
            if (continuation) return {action:"continue"};
            stage = "done";
            return {action:"end"};
          }
          return {action: "continue"};
        }
        if (message.stopReason !== "stop" || toolResults.length) throw Error();
        if (stage === "done") {
          if (terminalText !== undefined && (message.content.length !== 1 || message.content[0].type !== "text"
              || message.content[0].text !== terminalText)) throw Error();
          return {action: "end"};
        }
        if (stage !== "reply" && stage !== "inventory" && stage !== "revision" && stage !== "revision_reassess") throw Error();
        return {action: "continue"};
      },
    }, async () => {}, controller.signal, async (_, context) => {
      let call: string | undefined;
      let callId: string | undefined;
      let args = {};
      if (stage === "opening") {
        const opening: unknown[] = initial(textEntries(context.messages));
        let continuing = false;
        if (domainFirst) {
          opening.push("domain_v1");
          const vote = await ask("domain", digestOf(opening));
          if (vote && typeof vote === "object" && Object.hasOwn(vote, "continuation")) {
            fields(vote, "continuation");
            if (!actions.some(a => a.work === null && a.owner === vote.continuation)) throw Error();
            continuing = true;
            opening.push({continuation: vote.continuation});
          } else {
            fields(vote, "selected", "receipt");
            if (typeof vote.selected !== "string" ||
                !["remember", "understand", "imagine", "decide", "make", "change", "run"].includes(vote.selected) ||
                typeof vote.receipt !== "string" || !/^[a-f0-9]{64}$/.test(vote.receipt)) throw Error();
            opening.push({selected: vote.selected, receipt: vote.receipt});
          }
        }
        const result = await ask(document ? "document" : "world", digestOf(opening));
        firstOffer = !!result && typeof result === "object" && Object.hasOwn(result, "research");
        fields(result, "work", document ? "selection" : "revision", ...(firstOffer ? ["research"] : []));
        if (firstOffer && (document || bound || result.research !== true || result.work !== "discuss" ||
            result.revision || !reads.includes("read_source"))) throw Error();
        const {work} = result;
        const revision = document ? false : result.revision;
        if (document && (typeof result.selection !== "string" || !/^[a-f0-9]{64}$/.test(result.selection))) throw Error();
        if (typeof revision !== "boolean" || (work !== null && (typeof work !== "string" || !menu.includes(work))))
          throw Error();
        if (domainFirst && (continuing !== (work === null) || (continuing && revision))) throw Error();
        binding = digestOf([...opening, result]);
        const proposal = !revision && proposals.find(p => p.name === work);
        activeAction = actions.find(a => a.work === work);
        if (revision) {
          if (!revisionOffered || (work !== "discuss" && (work !== "read_source" || !reads.includes(work)))) throw Error();
          revising = true;
          call = work === "read_source" ? work : resolveRevision.name;
        } else if (activeAction) {
          call = actionName(activeAction);
        } else if (document && work) {
          call = "document_" + work;
        } else if (proposal) {
          pendingProposal = true;
          call = proposal.source ? "read_source" : placement.name;
        } else if (!revision && work && reads.includes(work)) {
          call = work;
          sourceScope = ["read_source","read_draft_and_source","read_saved_work_and_source"].includes(work);
        } else if (!bound && !revision && (work === "find" || work === "list" || work === "read_saved_lineup") && responses.includes(work)) {
          stage = "inventory";
        } else if (work === "discuss" || responses.includes(work)) {
          // Bind the original speakers without inventing a tool call for
          // conversation that is already in Pi's admitted prefix.
          if (work === "discuss" && withDialogue)
            binding = digestOf([binding, {conversation:textEntries(prompts.slice(0, -1))}]);
          stage = "reply";
        } else throw Error();
      } else if (stage === "revision") {
        call = resolveRevision.name;
      } else if (stage === "revision_write" || stage === "revision_reassess") {
        const result = await ask(stage, binding);
        if (result === "reassess" && stage === "revision_write") stage = "revision_reassess";
        else if (result === "written") stage = "done";
        else throw Error();
      } else if (stage === "arguments") {
        const pairs = textEntries(context.messages).map(m => [m.role,m.content]);
        const result = await ask("decide", evidence ? digestOf([pairs,evidence]) : offerDigest);
        if (named && result === "declined") stage = "done";
        else if (result && typeof result === "object" && "owner" in result) {
          checkReceipt(result);
          if (result.outcome !== "declined") throw Error();
          stage = "done";
        } else {
          fields(result, "name", "arguments");
          const tool = activeTools.find(t => t.name === result.name);
          if (!tool || !result.arguments || typeof result.arguments !== "object"
              || Array.isArray(result.arguments)) throw Error();
          call = tool.name;
          args = result.arguments;
        }
      } else if (stage === "place") {
        call = placement.name;
      } else if (canRead()) {
        if (!sourceScope || reviews >= maxReviews) throw Error();
        reviews++;
        const observation = context.messages.at(-1);
        if (observation?.role !== "toolResult" || observation.content.length !== 1 ||
            observation.content[0].type !== "text") throw Error();
        const result = await ask("review", binding, observation.content[0].text);
        if (result && typeof result === "object" && Object.hasOwn(result, "call_id")) {
          const read = acceptRead(result);
          callId = read.id;
          call = read.name;
          args = read.parsed;
        } else {
          fields(result, "move", "detail");
          if (result.move === "finish" ? result.detail !== "" :
              result.move !== "clarify" || !validDetail(result.detail)) throw Error();
          allowed = [];
        }
        binding = digestOf([binding, result]);
      } else if (stage === "catalog") {
        if (!catalogCall) throw Error();
        call = catalogCall;
      } else if (stage === "target") {
        const result = await ask("target", binding);
        fields(result, "operation", "selection");
        const {operation, selection} = result;
        if (typeof selection !== "string" || !/^[a-f0-9]{64}$/.test(selection)
            || (operation !== null && (typeof operation !== "string" || !allowed.includes(operation)))) throw Error();
        binding = digestOf([binding, result]);
        call = operation ?? placementResult.name;
      } else if (stage === "choose") {
        const result = await ask("choose", binding);
        fields(result, "operation", "selection");
        const {operation, selection} = result;
        if (typeof operation !== "string" || !allowed.includes(operation)
            || typeof selection !== "string" || !/^[a-f0-9]{64}$/.test(selection)) throw Error();
        binding = digestOf([binding, result]);
        if (!resumed && !document && operation === "finish_retrieval") stage = revising ? "revision" : "reply";
        else {
          settledBatch = operation === "select_candidates";
          call = operation;
        }
      } else if (stage === "inventory") {
        const result = await ask("inventory", binding);
        fields(result, "written");
        if (typeof result.written !== "string" || !result.written.trim()) throw Error();
        terminalText = result.written;
        stage = "done";
      } else if (stage === "reply") {
        // Immutable session packets have their own frozen source and speaker layout.
        const result = bound ? await ask("session_write", binding)
          : await ask("write", binding, textEntries(context.messages));
        if (firstOffer && result && typeof result === "object" && Object.hasOwn(result, "call_id")) {
          const read = acceptRead(result);
          firstOffer = false;
          sourceScope = true;
          reviews++;
          binding = digestOf([binding, result]);
          callId = read.id;
          call = read.name;
          args = read.parsed;
        } else if (bound) {
          if (result !== "written") throw Error();
        } else {
          fields(result, "written");
          if (typeof result.written !== "string" || !result.written.trim()) throw Error();
          terminalText = result.written;
        }
        if (!call) stage = "done";
      } else throw Error();
      const stream = createAssistantMessageEventStream();
      const reason = call ? "toolUse" : "stop";
      const message = assistant(call ? [{type:"toolCall", id:callId ?? String(sequence), name:call, arguments:args}]
        : terminalText === undefined ? [] : [{type:"text", text:terminalText}], reason);
      stream.push({type:"done", reason, message});
      return stream;
    });
    if ((stage as string) !== "done") throw Error();
    return;
  }


}

async function serve() {
  for await (const start of input) {
    try {
      await invoke(start);
      emit("complete");
    } catch (error) {
      if (error instanceof Cancelled) emit("cancelled");
      else if (error instanceof HostFailure) emit("failed");
      else throw error;
    }
  }
}
serve().catch(() => process.exit(1));
