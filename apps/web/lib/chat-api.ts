const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type ChatMessage = { role: "user" | "assistant"; content: string };

/**
 * Sends the conversation and calls onText for each piece of the reply.
 * Resolves when the reply is complete, and throws an Error with a readable message if it fails.
 */
export async function streamChat(
  messages: ChatMessage[],
  onText: (text: string) => void,
  signal: AbortSignal,
): Promise<{ truncated: boolean }> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/v1/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages }),
      signal,
    });
  } catch (error) {
    if (signal.aborted) throw error;
    throw new Error("Can't reach the Cognio AI server. Check that it is running, then try again.");
  }

  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : null;
    throw new Error(detail ?? "The server could not accept that message.");
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) throw new Error("The reply was interrupted. Try again.");

    // A network chunk can hold half an event or several, so only read complete ones.
    buffer += value;
    const events = buffer.split("\n\n");
    buffer = events.pop() ?? "";

    for (const event of events) {
      const [nameLine, dataLine] = event.split("\n");
      const name = nameLine.replace("event: ", "");
      const data = JSON.parse(dataLine.replace("data: ", ""));

      if (name === "delta") onText(data.text);
      if (name === "error") throw new Error(data.message);
      if (name === "done") return { truncated: data.truncated };
    }
  }
}
