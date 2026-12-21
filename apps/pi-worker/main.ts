import { runAgentLoop, type AgentTool } from "@earendil-works/pi-agent-core";
import { createAssistantMessageEventStream, type AssistantMessage, type Message } from "@earendil-works/pi-ai";
import { obj, oneOf, tuple, lit } from "@earendil-works/pi-schema";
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
  fields(start, "phase", "messages", ...(world ? ["menu"] : []), ...(named ? ["offer"] : []), ...(chained ? ["nextOffer"] : []));
  if (start.phase !== "world" && start.phase !== "decide" && start.phase !== "write") throw Error();
  if (world !== (start.phase === "world") || (world && named)) throw Error();
  let phase = start.phase;
  if (!Array.isArray(start.messages) || !(start.messages.length % 2)) throw Error();
  const prompts: Message[] = start.messages.map((entry, index) => {
    fields(entry, "role", "content");
    if (entry.role !== (index % 2 ? "assistant" : "user") || typeof entry.content !== "string") throw Error();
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

  if (world) {
    // A decision is a provider result, not an invocation of a synthetic tool.
    // Only the reply continues in this run. Transfer other work exactly once.
    const menu = start.menu;
    if (!Array.isArray(menu) || !menu.includes("discuss") || menu.some(k => typeof k !== "string" || !k)
        || new Set(menu).size !== menu.length) throw Error();
    let selection: { work: string | null; revision: boolean } | undefined;
    let finished = false;
    let material: unknown;
    const binding = () => digestOf([start.messages, menu, selection]);
    await runAgentLoop(prompts, { messages: [] }, {
      model,
      prepareRequest: async () => {
        if (selection) material = await ask("context", binding());
      },
      // A synthetic decision completion must never enter the writer dialogue.
      transformContext: async messages => messages.slice(0, prompts.length),
      convertToLlm: messages => selection ? writerMessages(messages, material) : messages,
      finishTurn: async ({message}) => {
        if (message.stopReason !== "stop" || !selection) throw Error();
        if (finished) return { action: "end" };
        if (selection.work === "discuss" && !selection.revision) return { action: "continue" };
        if (await ask("handoff", binding()) !== "transferred") throw Error();
        finished = true;
        return { action: "end" };
      },
    }, async () => {}, controller.signal, async (_, context) => {
      if (finished) throw Error();
      const dialogue = textEntries(context.messages);
      if (!selection) {
        const result = await ask("world", digestOf([dialogue, menu]));
        fields(result, "work", "revision");
        const {work, revision} = result;
        if (typeof revision !== "boolean" || (work !== null && (typeof work !== "string" || !menu.includes(work))))
          throw Error();
        selection = {work, revision};
      } else {
        if (await ask("write", binding(), dialogue) !== "written") throw Error();
        finished = true;
      }
      const stream = createAssistantMessageEventStream();
      stream.push({type: "done", reason: "stop", message: assistant([], "stop")});
      return stream;
    });
    if (!finished) throw Error();
    return;
  }

  let reassessing = false;
  const acquire: AgentTool = {
    name: "apply_selection", label: "Apply selection", description: "Apply the last authorized decision",
    parameters: obj({}), replay: "never",
    async execute() {
      try {
        const next = await ask("apply");
        if (next !== "decide" && next !== "write") throw Error();
        if (reassessing && next !== "write") throw Error();
        phase = next;
        return { content: [], details: undefined };
      } catch (error) {
        // Pi normally turns tool errors into a new model turn. Fence it out.
        controller.abort(error);
        throw error;
      }
    },
  };
  // The host supplies the finite signature for this decision. Pi validates
  // the selected aliases before the host checks the canonical call digest.
  let continuation: AgentTool[] | undefined;
  let evidence: unknown;
  function offeredTool(offer: unknown): AgentTool {
    fields(offer, "name", "description", "choices");
    const { name, description, choices } = offer;
    if (phase !== "decide" || typeof name !== "string" || typeof description !== "string"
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
          fields(result, "outcome", ...(next && result && typeof result === "object" && "advance" in result ? ["advance"] : []));
          if (typeof result.outcome !== "string") throw Error();
          if ("advance" in result) {
            if (result.advance !== true || result.outcome !== "committed" || !next) throw Error();
            continuation = [next];
            next = undefined;
          }
          return { content: [{ type: "text", text: result.outcome }], details: result };
        } catch (error) {
          controller.abort(error);
          throw error;
        }
      },
    };
  }
  let tools = [named ? offeredTool(start.offer) : acquire];
  let next = chained ? offeredTool(start.nextOffer) : undefined;
  if (next?.name === tools[0].name) throw Error();
  let written = false;
  await runAgentLoop(prompts, { messages: [], tools }, {
    model, toolExecution: "sequential",
    // The host holds evidence and the authorized candidate set. Keep Pi's
    // synthetic tool declarations, local calls and results out of that dialogue.
    transformContext: async messages => named ? messages.filter(m => m.role !== "system") : messages.filter(m => m.role === "user"
      || (m.role === "assistant" && m.stopReason === "stop")),
    convertToLlm: messages => messages,
    finishTurn: async ({ toolResults }) => {
      controller.signal.throwIfAborted();
      if (toolResults.some(t => t.isError)) throw Error();
      if (named && !continuation) {
        written = true;
        return { action: "end" };
      }
    },
    prepareNextTurn: async ({context}) => {
      if (!continuation) return;
      tools = continuation;
      continuation = undefined;
      return {context: {...context, tools}};
    },
  }, async () => {}, controller.signal, async (_, context) => {
    if (written) throw Error();
    const stream = createAssistantMessageEventStream();
    // Only the original dialogue crosses the host boundary. Prior local
    // calls and tool results are carried by Pi, never serialized as user text.
    const dialogue = (named ? prompts : context.messages).map(m => {
      if (m.role === "user" && typeof m.content === "string") return [m.role, m.content];
      if (m.role === "assistant" && m.content.length === 1 && m.content[0].type === "text")
        return [m.role, m.content[0].text];
      throw Error();
    });
    const digest = digestOf(evidence ? [dialogue, evidence] : dialogue);
    const result = await ask(phase, digest);
    let tool = tools[0];
    let args = {};
    if (named && result !== "declined") {
      fields(result, "name", "arguments");
      const selected = tools.find(t => t.name === result.name);
      if (!selected || !result.arguments || typeof result.arguments !== "object"
        || Array.isArray(result.arguments)) throw Error();
      tool = selected;
      args = result.arguments;
    } else if (named) {
      written = true;
    } else if (phase === "write" && result === "reassess" && !reassessing) {
      reassessing = true;
    } else if (result !== (phase === "decide" ? "selected" : "written")) throw Error();
    written ||= result === "written";
    const reason = written ? "stop" : "toolUse";
    const message = assistant(written ? [] :
      [{ type: "toolCall", id: String(sequence), name: tool.name, arguments: args }], reason);
    stream.push({ type: "done", reason, message });
    return stream;
  });
  if (!written) throw Error();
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
