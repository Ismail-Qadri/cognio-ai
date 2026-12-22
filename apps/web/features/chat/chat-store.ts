import { streamChat, type ChatMessage } from "@/lib/chat-api";
import type { Chat, Exchange } from "./types";

/**
 * Holds every chat outside React, so a reply keeps arriving while the reader opens another chat.
 * Chats are saved in this browser only.
 */
const STORAGE_KEY = "cognio.chats";
const MAX_CHATS = 50;
// Older messages are left out, which keeps each call small.
const EXCHANGES_TO_SEND = 10;

const NO_CHATS: Chat[] = [];
let chats: Chat[] | null = null; // Newest first. Null until first read in the browser.
const listeners = new Set<() => void>();
const requests = new Map<string, AbortController>();

export function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getChats(): Chat[] {
  chats ??= load();
  return chats;
}

export const getServerChats = () => NO_CHATS;

function load(): Chat[] {
  try {
    const saved: Chat[] = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]");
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
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(getChats()));
  } catch {
    // Storage can be full or blocked. The chat still works, but it won't be there after a refresh.
  }
}

function set(next: Chat[]) {
  chats = next.slice(0, MAX_CHATS);
  listeners.forEach((listener) => listener());
}

/** Asks in an existing chat, or starts a new one. Returns the chat's id. */
export function ask(question: string, chatId?: string): string {
  const chat = getChats().find((one) => one.id === chatId);
  return send(chat?.id ?? crypto.randomUUID(), chat?.exchanges ?? [], question);
}

/** Replaces the last answer with a new one. */
export function askAgain(chatId: string) {
  const chat = getChats().find((one) => one.id === chatId);
  const last = chat?.exchanges.at(-1);
  if (chat && last) send(chatId, chat.exchanges.slice(0, -1), last.question);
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

function send(chatId: string, previous: Exchange[], question: string): string {
  const exchange: Exchange = { id: crypto.randomUUID(), question, answer: "", status: "writing" };
  const others = getChats().filter((one) => one.id !== chatId);
  set([{ id: chatId, exchanges: [...previous, exchange] }, ...others]);
  save();
  void receive(chatId, exchange.id, toMessages(previous, question));
  return chatId;
}

async function receive(chatId: string, exchangeId: string, messages: ChatMessage[]) {
  const controller = new AbortController();
  requests.set(chatId, controller);

  const update = (change: (exchange: Exchange) => Partial<Exchange>) =>
    set(
      getChats().map((chat) =>
        chat.id !== chatId
          ? chat
          : {
              ...chat,
              exchanges: chat.exchanges.map((one) =>
                one.id === exchangeId ? { ...one, ...change(one) } : one,
              ),
            },
      ),
    );

  try {
    const { truncated } = await streamChat(
      messages,
      (text) => update((one) => ({ answer: one.answer + text })),
      controller.signal,
    );
    update(() => ({ status: truncated ? "cut-off" : "done" }));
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
  }
}

function toMessages(exchanges: Exchange[], question: string): ChatMessage[] {
  const history = exchanges
    .filter((exchange) => exchange.answer && exchange.status !== "failed")
    .slice(-EXCHANGES_TO_SEND)
    .flatMap((exchange): ChatMessage[] => [
      { role: "user", content: exchange.question },
      { role: "assistant", content: exchange.answer.slice(0, 20000) },
    ]);
  return [...history, { role: "user", content: question }];
}
