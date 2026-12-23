import {
  streamChat,
  streamDecision,
  type ChatMessage,
  type Mode,
  type Outcome,
  type Source,
  type Step,
} from "@/lib/chat-api";
import { citedNumbers, type Chat, type Exchange } from "./types";

/**
 * Holds every chat outside React, so a reply keeps arriving while the reader opens another chat.
 * Chats are saved in this browser only, separately for each person who signs in.
 */
const SHARED_KEY = "cognio.chats"; // Used before sign-in existed.
const MAX_CHATS = 50;
// Older messages are left out, which keeps each call small.
const EXCHANGES_TO_SEND = 10;

const NO_CHATS: Chat[] = [];
let chats: Chat[] = NO_CHATS; // Newest first.
let storageKey: string | null = null;
let onReplyEnd: () => void = () => {};
const listeners = new Set<() => void>();
const requests = new Map<string, AbortController>();

export function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export const getChats = () => chats;

export const getServerChats = () => NO_CHATS;

/** Loads one person's chats. Returns a function that stops replies and closes them again. */
export function openChatsFor(email: string, whenReplyEnds: () => void): () => void {
  storageKey = `${SHARED_KEY}.${email}`;
  onReplyEnd = whenReplyEnds;
  set(load(storageKey));

  return () => {
    requests.forEach((request) => request.abort());
    requests.clear();
    storageKey = null;
    onReplyEnd = () => {};
    set(NO_CHATS);
  };
}

function load(key: string): Chat[] {
  try {
    // The first person to sign in keeps the chats made before sign-in existed.
    const old = localStorage.getItem(SHARED_KEY);
    if (old && !localStorage.getItem(key)) localStorage.setItem(key, old);
    localStorage.removeItem(SHARED_KEY);

    const saved: Chat[] = JSON.parse(localStorage.getItem(key) ?? "[]");
    // A reply that was still arriving when the page closed cannot continue.
    return saved.map((chat) => ({
      ...chat,
      exchanges: chat.exchanges.map((one) =>
        one.status === "writing" ? { ...one, status: "stopped" } : one,
      ),
    }));
  } catch {
    return [];
  }
}

function save() {
  if (!storageKey) return;
  try {
    localStorage.setItem(storageKey, JSON.stringify(chats));
  } catch {
    // Storage can be full or blocked. The chat still works, but it won't be there after a refresh.
  }
}

function set(next: Chat[]) {
  chats = next.slice(0, MAX_CHATS);
  listeners.forEach((listener) => listener());
}

/** Asks in an existing chat, or starts a new one. Returns the chat's id. */
export function ask(question: string, mode: Mode, chatId?: string): string {
  const chat = getChats().find((one) => one.id === chatId);
  return send(chat?.id ?? crypto.randomUUID(), chat?.exchanges ?? [], question, mode);
}

/** Replaces the last answer with a new one. */
export function askAgain(chatId: string) {
  const chat = getChats().find((one) => one.id === chatId);
  const last = chat?.exchanges.at(-1);
  if (chat && last) {
    // Answers saved before modes existed have none, but those with sources used documents.
    const mode = last.mode ?? (last.sources ? "documents" : "chat");
    send(chatId, chat.exchanges.slice(0, -1), last.question, mode);
  }
}

/** Answers an agent that is waiting for approval. This also works after a refresh. */
export function decide(chatId: string, exchange: Exchange, approved: boolean) {
  if (!exchange.approval) return;
  const { runId } = exchange.approval;
  change(chatId, exchange.id, () => ({ status: "writing", approval: undefined }));
  save();
  void receive(chatId, exchange.id, (listeners, signal) =>
    streamDecision({ runId, approved }, listeners, signal),
  );
}

export function stop(chatId: string) {
  requests.get(chatId)?.abort();
}

/** Deletes a chat and returns a function that brings it back. */
export function remove(chatId: string): () => void {
  stop(chatId);
  const index = getChats().findIndex((one) => one.id === chatId);
  const [removed] = getChats().slice(index, index + 1);
  set(getChats().filter((one) => one.id !== chatId));
  save();

  return () => {
    const exchanges = removed.exchanges.map(
      (one): Exchange => (one.status === "writing" ? { ...one, status: "stopped" } : one),
    );
    set(getChats().toSpliced(index, 0, { ...removed, exchanges }));
    save();
  };
}

function send(
  chatId: string,
  previous: Exchange[],
  question: string,
  mode: Mode,
): string {
  const exchange: Exchange = {
    id: crypto.randomUUID(),
    question,
    answer: "",
    status: "writing",
    mode,
  };
  const others = getChats().filter((one) => one.id !== chatId);
  set([{ id: chatId, exchanges: [...previous, exchange] }, ...others]);
  save();
  const messages = toMessages(previous, question);
  void receive(chatId, exchange.id, (listeners, signal) =>
    streamChat({ messages, mode }, listeners, signal),
  );
  return chatId;
}

function change(
  chatId: string,
  exchangeId: string,
  getChanges: (exchange: Exchange) => Partial<Exchange>,
) {
  set(
    getChats().map((chat) =>
      chat.id !== chatId
        ? chat
        : {
            ...chat,
            exchanges: chat.exchanges.map((one) =>
              one.id === exchangeId ? { ...one, ...getChanges(one) } : one,
            ),
          },
    ),
  );
}

type Request = (
  listeners: Parameters<typeof streamChat>[1],
  signal: AbortSignal,
) => Promise<Outcome>;

/** Runs a request and adds everything that arrives to one exchange. */
async function receive(chatId: string, exchangeId: string, request: Request) {
  const controller = new AbortController();
  requests.set(chatId, controller);
  const update = (getChanges: (exchange: Exchange) => Partial<Exchange>) =>
    change(chatId, exchangeId, getChanges);

  try {
    const outcome = await request(
      {
        onText: (text) => update((one) => ({ answer: one.answer + text })),
        onSources: (sources) => update(() => ({ sources })),
        onStep: (step) => update(({ steps = [] }) => ({ steps: withStep(steps, step) })),
        onReplace: (text) => update(() => ({ answer: text })),
        onMap: (map) => update(({ maps = [] }) => ({ maps: [...maps, map] })),
      },
      controller.signal,
    );
    // A paused agent may still cite any source, so keep all of them until it finishes.
    update((one) =>
      outcome.status === "waiting" ? outcome : { ...outcome, sources: withoutUnusedText(one) },
    );
  } catch (error) {
    if (controller.signal.aborted) {
      update(() => ({ status: "stopped" }));
    } else {
      const message = error instanceof Error ? error.message : "Something went wrong. Try again.";
      update(() => ({ status: "failed", error: message }));
    }
  } finally {
    if (requests.get(chatId) === controller) requests.delete(chatId);
    save();
    onReplyEnd();
  }
}

function toMessages(exchanges: Exchange[], question: string): ChatMessage[] {
  const history = exchanges
    .filter((exchange) => exchange.answer && exchange.status !== "failed")
    .slice(-EXCHANGES_TO_SEND)
    .flatMap((exchange): ChatMessage[] => [
      { role: "user", content: exchange.question },
      { role: "assistant", content: withoutCitations(exchange).slice(0, 20000) },
    ]);
  return [...history, { role: "user", content: question }];
}

/** An agent can read a whole document. Keep only the text it cited, to save browser storage. */
function withoutUnusedText({ answer, sources }: Exchange): Source[] | undefined {
  return sources?.map((source, index) =>
    citedNumbers(answer).has(index + 1) ? source : { ...source, text: "" },
  );
}

/** Every question gets its own sources, so old numbers like [1] would point to the wrong text. */
function withoutCitations({ answer, sources }: Exchange): string {
  return sources ? answer.replace(/ ?\[\d+(?:, ?\d+)*\]/g, "") : answer;
}

/** A step arrives twice: when it starts, and again when it finishes. */
function withStep(steps: Step[], step: Step): Step[] {
  return steps.some((one) => one.id === step.id)
    ? steps.map((one) => (one.id === step.id ? step : one))
    : [...steps, step];
}
