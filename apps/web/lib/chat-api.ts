import { ApiError, postJson } from "./api";

export type ChatMessage = { role: "user" | "assistant"; content: string };

/** A piece of a document that was given to the AI. Its number in an answer is its place in the list. */
export type Source = { document: string; page: number | null; text: string };

/** One use of a tool by the agent. */
export type Step = {
  id: string;
  label: string;
  status: "running" | "done" | "failed";
  detail: string;
};

/** "chat" answers directly, "documents" searches them first, and "agent" chooses its own tools. */
export type Mode = "chat" | "documents" | "agent";

type Question = { messages: ChatMessage[]; mode: Mode };
type Listeners = {
  onText: (text: string) => void;
  onSources: (sources: Source[]) => void;
  onStep: (step: Step) => void;
};

/**
 * Sends the conversation, then reports sources, steps and each piece of the reply as they arrive.
 * Resolves when the reply is complete, and throws an ApiError with a readable message if it fails.
 */
export async function streamChat(
  { messages, mode }: Question,
  { onText, onSources, onStep }: Listeners,
  signal: AbortSignal,
): Promise<{ truncated: boolean }> {
  const response = await (mode === "agent"
    ? postJson("/agent/stream", { messages }, signal)
    : postJson("/chat/stream", { messages, use_documents: mode === "documents" }, signal));
  if (!response.body) throw new ApiError("The reply was empty. Try again.");

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) throw new ApiError("The reply was interrupted. Try again.");

    // A network chunk can hold half an event or several, so only read complete ones.
    buffer += value;
    const events = buffer.split("\n\n");
    buffer = events.pop() ?? "";

    for (const event of events) {
      const [nameLine, dataLine] = event.split("\n");
      const name = nameLine.replace("event: ", "");
      const data = JSON.parse(dataLine.replace("data: ", ""));

      if (name === "sources") onSources(data.sources);
      if (name === "step") onStep(data);
      if (name === "delta") onText(data.text);
      if (name === "error") throw new ApiError(data.message);
      if (name === "done") return { truncated: data.truncated };
    }
  }
}
