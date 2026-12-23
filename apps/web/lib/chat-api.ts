import { ApiError, postJson } from "./api";

export type ChatMessage = { role: "user" | "assistant"; content: string };

/** A piece of a document that was given to the AI. Its number in an answer is its place in the list. */
export type Source = { document: string; page: number | null; text: string };

type Question = { messages: ChatMessage[]; useDocuments: boolean };
type Listeners = { onText: (text: string) => void; onSources: (sources: Source[]) => void };

/**
 * Sends the conversation, then reports the sources and each piece of the reply as they arrive.
 * Resolves when the reply is complete, and throws an ApiError with a readable message if it fails.
 */
export async function streamChat(
  { messages, useDocuments }: Question,
  { onText, onSources }: Listeners,
  signal: AbortSignal,
): Promise<{ truncated: boolean }> {
  const response = await postJson(
    "/chat/stream",
    { messages, use_documents: useDocuments },
    signal,
  );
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
      if (name === "delta") onText(data.text);
      if (name === "error") throw new ApiError(data.message);
      if (name === "done") return { truncated: data.truncated };
    }
  }
}
