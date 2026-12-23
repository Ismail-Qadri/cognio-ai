import type { Mode, Source, Step } from "@/lib/chat-api";

export type Exchange = {
  id: string;
  question: string;
  answer: string;
  status: "writing" | "done" | "stopped" | "cut-off" | "failed";
  error?: string;
  mode?: Mode;
  steps?: Step[];
  sources?: Source[];
};

export type Chat = {
  id: string;
  exchanges: Exchange[];
};

export function chatTitle(chat: Chat): string {
  return chat.exchanges[0]?.question ?? "New chat";
}

export function isWriting(chat: Chat | undefined): boolean {
  return chat?.exchanges.at(-1)?.status === "writing";
}

/** Finds the sources an answer cites, written as [1] or [1, 2]. */
export function citedNumbers(answer: string): Set<number> {
  const groups = answer.matchAll(/\[(\d+(?:, ?\d+)*)\]/g);
  return new Set([...groups].flatMap(([, numbers]) => numbers.split(",").map(Number)));
}
