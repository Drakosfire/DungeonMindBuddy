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

function writerMessages(messages: Message[], material: unknown, historyRead?: ReturnType<typeof textEntries>): Message[] {
  fields(material, "work", "rules", "evidence");
  if (typeof material.rules !== "string") throw Error();
  const dialogue = textEntries(messages);
  const question = dialogue.pop();
  if (question?.role !== "user") throw Error();
  // Preserve the existing World provider schema and attribution.
  const history = (historyRead ?? dialogue).map(({role, content}) => ({content, role}));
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
  const actionsOffered = registered && "actions" in start;
  const responsesOffered = registered && "responses" in start;
  const revisionOffered = registered && "objective" in start;
  fields(start, "phase", "messages", ...(responsesOffered ? ["responses"] : []),
    ...(revisionOffered ? ["objective"] : []), ...(actionsOffered ? ["actions"] : []), ...(proposalsOffered ? ["proposals"] : []), ...(registered ? ["reads"] : []), ...(world ? ["menu"] : []), ...(named ? ["offer"] : []), ...(chained ? ["nextOffer"] : []));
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
    if ((!world && phase !== "decide") || typeof name !== "string" || typeof description !== "string"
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

  if (world) {
    const menu = start.menu;
    if (!Array.isArray(menu) || !menu.includes("discuss") || menu.some(k => typeof k !== "string" || !k)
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
    if (revisionOffered && (typeof start.objective !== "string" || !/^[a-f0-9]{64}$/.test(start.objective))) throw Error();
    const initial = (messages: unknown) => [messages, menu, ...(registered ? [reads] : []),
      ...(proposalsOffered ? [proposals] : []), ...(actionsOffered ? [actions] : []),
      ...(responsesOffered ? [responses] : []), ...(revisionOffered ? [start.objective] : [])];
    let binding = "";
    let stage: "opening" | "arguments" | "review" | "choose" | "place" | "reply" | "revision" | "revision_write" | "revision_reassess" | "done" = "opening";
    const seen = new Set<string>();
    let reviews = 0;
    const maxReviews = 2;
    let settledBatch = false;
    let sourceScope = false;
    type Observation = {observation: string, offers: string[]};
    function readTool(name: string, request = false): AgentTool {
      return {
        name, label: name, description: "Execute only the bound, authorized read batch.",
        parameters: request ? obj({detail:str()}) : obj({}), replay: "never",
        async execute() {
          try {
            const result = await ask("read", binding);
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
    // Discussion can consult only the speaker pairs already admitted by
    // this Send. No origin, source, editor or second host request is involved.
    const conversation: AgentTool = {
      name: "read_conversation", label: "Conversation", replay: "never",
      description: "Read the admitted earlier exchanges with their original speakers.",
      parameters: obj({}),
      async execute() {
        const history = prompts.slice(0, -1);
        if (!history.length || history.length % 2) throw Error();
        const pairs = textEntries(history);
        return {content:[{type:"text",text:JSON.stringify(pairs)}], details:pairs};
      },
    };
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
    const initialTools = reads.map(k => readTool(k));
    if (revisionOffered) initialTools.push(resolveRevision);
    if (withDialogue) initialTools.push(conversation);
    if (proposals.length) initialTools.push(placement);
    initialTools.push(...actions.map(actionTool));
    if (new Set(initialTools.map(t => t.name)).size !== initialTools.length) throw Error();
    let admitted: ReturnType<typeof textEntries> | undefined;
    let allowed: string[] = [];
    await runAgentLoop(prompts, { messages: [], tools: initialTools }, {
      model, toolExecution: "sequential",
      prepareNextTurn: async ({context, toolResults}) => {
        if (activeAction && continuation) {
          stage = "arguments";
          activeTools = continuation;
          continuation = undefined;
          return {context:{...context,tools:activeTools}};
        }
        allowed = [];
        if (toolResults[0]?.toolName === resolveRevision.name) {
          binding = digestOf([binding, toolResults[0].details]);
          stage = "revision_write";
        } else if (toolResults[0]?.toolName === conversation.name) {
          if (!withDialogue || stage !== "opening" || admitted) throw Error();
          const pairs = toolResults[0].details;
          if (!Array.isArray(pairs) || pairs.length !== prompts.length - 1) throw Error();
          admitted = pairs as ReturnType<typeof textEntries>;
          binding = digestOf([binding, {conversation:admitted}]);
          stage = "reply";
        } else if (toolResults[0]?.toolName === placement.name) {
          if (!pendingProposal) throw Error();
          pendingProposal = false;
          binding = digestOf([binding, toolResults[0].details]);
          stage = "reply";
        } else if (toolResults.length) {
          const result = toolResults[0].details as Observation;
          binding = digestOf([binding, result]);
          allowed = result.offers;
          settledBatch = false;
          stage = allowed.includes("clarify") ? "review" : allowed.length ? "choose" : "reply";
        }
        if (stage === "reply" && pendingProposal) stage = "place";
        if (stage === "reply" && revising) stage = "revision";
        const tools = stage === "revision" ? [resolveRevision] : stage === "place" ? [placement] : stage === "review" ? [readTool("read_source", true)]
          : allowed.filter(k => k !== "finish_retrieval").map(k => readTool(k));
        return {context: {...context, tools}};
      },
      // Pi retains tool results. Only the admission-checked projection goes
      // to the final provider. A source never becomes a speaker.
      transformContext: async messages => messages.filter(m => m.role !== "system").slice(0, prompts.length),
      convertToLlm: async messages => stage === "reply"
        ? writerMessages(messages, await ask("context", binding), admitted) : messages,
      finishTurn: async ({message, toolResults}) => {
        controller.signal.throwIfAborted();
        if (message.stopReason === "toolUse") {
          if (toolResults.length !== 1 || toolResults[0].isError || !toolResults[0].details) throw Error();
          if (toolResults[0].toolName === resolveRevision.name && toolResults[0].details === "replayed") {
            stage = "done";
            return {action:"end"};
          }
          if (activeAction) {
            if (stage !== "arguments" && toolResults[0].toolName !== actionName(activeAction)) throw Error();
            if (continuation) return {action:"continue"};
            stage = "done";
            return {action:"end"};
          }
          return {action: "continue"};
        }
        if (message.stopReason !== "stop" || toolResults.length) throw Error();
        if (stage === "done") return {action: "end"};
        if (stage !== "reply" && stage !== "revision" && stage !== "revision_reassess") throw Error();
        return {action: "continue"};
      },
    }, async () => {}, controller.signal, async (_, context) => {
      let call: string | undefined;
      let args = {};
      if (stage === "opening") {
        const opening = initial(textEntries(context.messages));
        const result = await ask("world", digestOf(opening));
        fields(result, "work", "revision");
        const {work, revision} = result;
        if (typeof revision !== "boolean" || (work !== null && (typeof work !== "string" || !menu.includes(work))))
          throw Error();
        binding = digestOf([...opening, {work, revision}]);
        const proposal = !revision && proposals.find(p => p.name === work);
        activeAction = actions.find(a => a.work === work);
        if (revision) {
          if (!revisionOffered || (work !== "discuss" && (work !== "read_source" || !reads.includes(work)))) throw Error();
          revising = true;
          call = work === "read_source" ? work : resolveRevision.name;
        } else if (activeAction) {
          call = actionName(activeAction);
        } else if (proposal) {
          pendingProposal = true;
          call = proposal.source ? "read_source" : placement.name;
        } else if (!revision && work && reads.includes(work)) {
          call = work;
          sourceScope = ["read_source","read_draft_and_source","read_saved_work_and_source"].includes(work);
        }
        else if (!revision && work === "discuss" && withDialogue) call = conversation.name;
        else if (work === "discuss" || responses.includes(work)) stage = "reply";
        else throw Error();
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
        if (result && typeof result === "object" && "owner" in result) {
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
      } else if (stage === "review") {
        if (!sourceScope || reviews >= maxReviews) throw Error();
        reviews++;
        const result = await ask("review", binding);
        fields(result, "move", "detail");
        const {move, detail} = result;
        if (typeof move !== "string" || !allowed.includes(move) || typeof detail !== "string"
            || detail.trim() !== detail || detail.includes("\0") || [...detail].length > 320
            || (move === "finish") !== !detail) throw Error();
        binding = digestOf([binding, result]);
        if (move === "read_source") {
          call = move;
          args = {detail};
        } else stage = "reply";
      } else if (stage === "choose") {
        const result = await ask("choose", binding);
        fields(result, "operation", "selection");
        const {operation, selection} = result;
        if (typeof operation !== "string" || !allowed.includes(operation)
            || typeof selection !== "string" || !/^[a-f0-9]{64}$/.test(selection)) throw Error();
        binding = digestOf([binding, result]);
        if (operation === "finish_retrieval") stage = revising ? "revision" : "reply";
        else {
          settledBatch = operation === "select_candidates";
          call = operation;
        }
      } else if (stage === "reply") {
        if (await ask("write", binding, textEntries(context.messages)) !== "written") throw Error();
        stage = "done";
      } else throw Error();
      const stream = createAssistantMessageEventStream();
      const reason = call ? "toolUse" : "stop";
      const message = assistant(call ? [{type:"toolCall", id:String(sequence), name:call, arguments:args}] : [], reason);
      stream.push({type:"done", reason, message});
      return stream;
    });
    if ((stage as string) !== "done") throw Error();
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
  let tools = [named ? offeredTool(start.offer) : acquire];
  next = chained ? offeredTool(start.nextOffer) : undefined;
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
