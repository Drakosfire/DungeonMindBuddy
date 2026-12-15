import { runAgentLoop, type AgentTool } from "@earendil-works/pi-agent-core";
import { createAssistantMessageEventStream, type AssistantMessage, type Message } from "@earendil-works/pi-ai";
import { obj, oneOf } from "@earendil-works/pi-schema";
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
function emit(event: string, digest?: string) {
  process.stdout.write(JSON.stringify({ event, sequence: ++sequence, digest }) + "\n");
}
class Cancelled extends Error {}
class HostFailure extends Error {}

async function invoke(start: unknown) {
  const named = !!start && typeof start === "object" && "offer" in start;
  const chained = named && "nextOffer" in start;
  fields(start, "phase", "messages", ...(named ? ["offer"] : []), ...(chained ? ["nextOffer"] : []));
  if (start.phase !== "decide" && start.phase !== "write") throw Error();
  let phase = start.phase;
  if (!Array.isArray(start.messages) || !(start.messages.length % 2)) throw Error();
  const prompts: Message[] = start.messages.map((entry, index) => {
    fields(entry, "role", "content");
    if (entry.role !== (index % 2 ? "assistant" : "user") || typeof entry.content !== "string") throw Error();
    return entry.role === "user" ? { role: "user", content: entry.content, timestamp: 0 }
      : assistant([{ type: "text", text: entry.content }], "stop");
  });
  const controller = new AbortController();
  async function ask(event: string, digest?: string) {
    controller.signal.throwIfAborted();
    emit(event, digest);
    const { value } = await input.next();
    fields(value, "sequence", "result");
    if (value.sequence !== sequence) throw Error();
    if (value.result === "cancel") throw new Cancelled();
    if (value.result === "failed") throw new HostFailure();
    return value.result;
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
  let observation: string | undefined;
  let advance = false;
  function offeredTool(offer: unknown): AgentTool {
    fields(offer, "name", "description", "choices");
    const { name, description, choices } = offer;
    if (phase !== "decide" || typeof name !== "string" || typeof description !== "string"
      || !choices || typeof choices !== "object" || Array.isArray(choices)) throw Error();
    const properties = Object.entries(choices).map(([field, values]) => {
      if (!Array.isArray(values) || !values.length || values.some(v => typeof v !== "string")) throw Error();
      return [field, oneOf(values)];
    });
    if (!properties.length) throw Error();
    return {
      name, label: name, description, parameters: obj(Object.fromEntries(properties)), replay: "never",
      async execute(_, args) {
        try {
          const digest = createHash("sha256").update(JSON.stringify([name, args])).digest("hex");
          const result = await ask("invoke", digest);
          fields(result, "outcome", ...(next && result && typeof result === "object" && "advance" in result ? ["advance"] : []));
          if ("advance" in result) {
            if (result.advance !== true || result.outcome !== "committed" || !next) throw Error();
            advance = true;
          }
          if (typeof result.outcome !== "string") throw Error();
          observation = result.outcome;
          return { content: [{ type: "text", text: observation }], details: result };
        } catch (error) {
          controller.abort(error);
          throw error;
        }
      },
    };
  }
  let tool = named ? offeredTool(start.offer) : acquire;
  let next = chained ? offeredTool(start.nextOffer) : undefined;
  if (next?.name === tool.name) throw Error();
  const tools = next ? [tool, next] : [tool];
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
    },
  }, async () => {}, controller.signal, async (_, context) => {
    if (written) throw Error();
    const stream = createAssistantMessageEventStream();
    if (advance && next) {
      tool = next;
      next = undefined;
      advance = false;
      observation = undefined;
    }
    if (observation !== undefined) {
      written = true;
      stream.push({ type: "done", reason: "stop", message: assistant([], "stop") });
      return stream;
    }
    // Only the original dialogue crosses the host boundary. Prior local
    // calls and tool results are carried by Pi, never serialized as user text.
    const dialogue = (named ? prompts : context.messages).map(m => {
      if (m.role === "user" && typeof m.content === "string") return [m.role, m.content];
      if (m.role === "assistant" && m.content.length === 1 && m.content[0].type === "text")
        return [m.role, m.content[0].text];
      throw Error();
    });
    const digest = createHash("sha256").update(JSON.stringify(dialogue)).digest("hex");
    const result = await ask(phase, digest);
    let args = {};
    if (named && result !== "declined") {
      fields(result, "name", "arguments");
      if (result.name !== tool.name || !result.arguments || typeof result.arguments !== "object"
        || Array.isArray(result.arguments)) throw Error();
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
