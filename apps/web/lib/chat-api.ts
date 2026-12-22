import { ApiError, postJson } from "./api";

export type ChatMessage = { role: "user" | "assistant"; content: string };

/**
 * Sends the conversation and calls onText for each piece of the reply.
 * Resolves when the reply is complete, and throws an ApiError with a readable message if it fails.
 */
export async function streamChat(
  messages: ChatMessage[],
  onText: (text: string) => void,
  signal: AbortSignal,
): Promise<{ truncated: boolean }> {
  const response = await postJson("/chat/stream", { messages }, signal);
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

      if (name === "delta") onText(data.text);
      if (name === "error") throw new ApiError(data.message);
      if (name === "done") return { truncated: data.truncated };
    }
  }
}
