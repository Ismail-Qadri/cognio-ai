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

export type Place = {
  id: string;
  name: string;
  category: string;
  address: string;
  lat: number;
  lon: number;
};

/** A map from the agent. Without a radius, it shows the distance from the origin to one place. */
export type MapView = {
  title: string;
  origin: Place;
  radius_m: number | null;
  places: (Place & { distance_m: number })[]; // Closest first.
  total: number;
  // The way by car, without traffic. Missing if there is none, or on maps saved before it existed.
  road?: { distance_m: number; minutes: number; path: [lon: number, lat: number][] } | null;
};

/** "chat" answers directly, "documents" searches them first, and "agent" chooses its own tools. */
export type Mode = "chat" | "documents" | "agent";

/** What the agent wants to do. It has paused and is waiting for a decision. */
export type Approval = { runId: string; actions: { label: string; preview: string }[] };

type Question = { messages: ChatMessage[]; mode: Mode };
type Listeners = {
  onText: (text: string) => void;
  onSources: (sources: Source[]) => void;
  onStep: (step: Step) => void;
  onMap: (map: MapView) => void;
  onReplace: (text: string) => void; // A corrected answer, instead of everything so far.
};

/** How a reply ended. An agent that needs approval ends with "waiting". */
export type Outcome = { status: "done" | "cut-off" } | { status: "waiting"; approval: Approval };

/**
 * Sends the conversation, then reports sources, steps, maps and each piece of the reply as they arrive.
 * Throws an ApiError with a readable message if it fails.
 */
export async function streamChat(
  { messages, mode }: Question,
  listeners: Listeners,
  signal: AbortSignal,
): Promise<Outcome> {
  const response = await (mode === "agent"
    ? postJson("/agent/stream", { messages, time_zone: timeZone() }, signal)
    : postJson("/chat/stream", { messages, use_documents: mode === "documents" }, signal));
  return readReply(response, listeners);
}

/** For example "Asia/Kolkata", so that "today" means the reader's today. */
function timeZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone;
}

/** Answers a paused agent, which then continues where it stopped. */
export async function streamDecision(
  { runId, approved }: { runId: string; approved: boolean },
  listeners: Listeners,
  signal: AbortSignal,
): Promise<Outcome> {
  return readReply(await postJson(`/agent/runs/${runId}/decision`, { approved }, signal), listeners);
}

async function readReply(
  response: Response,
  { onText, onSources, onStep, onMap, onReplace }: Listeners,
): Promise<Outcome> {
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
      if (name === "map") onMap(data);
      if (name === "delta") onText(data.text);
      if (name === "replace") onReplace(data.text);
      if (name === "error") throw new ApiError(data.message);
      if (name === "approval") {
        return { status: "waiting", approval: { runId: data.run_id, actions: data.actions } };
      }
      if (name === "done") return { status: data.truncated ? "cut-off" : "done" };
    }
  }
}
