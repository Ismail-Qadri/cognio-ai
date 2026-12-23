import { useEffect, useState } from "react";

import { callApi } from "@/lib/api";

type ToolUse = { name: string; seconds: number; worked: boolean };
type Answer = {
  at: string;
  kind: "chat" | "documents" | "agent" | "approval" | "a2a";
  outcome: "done" | "waiting" | "failed" | "stopped";
  error: string;
  seconds: number;
  model_calls: number;
  input_tokens: number;
  output_tokens: number;
  check: string;
  tools: ToolUse[];
};
type Activity = {
  questions: number;
  failures: number;
  corrections: number;
  model_calls: number;
  tokens: number;
  typical_seconds: number | null;
  slow_seconds: number | null;
  tools: { name: string; uses: number; failures: number; typical_seconds: number }[];
  recent: Answer[];
  can_see_everyone: boolean;
};

const KINDS: Record<Answer["kind"], string> = {
  chat: "Chat",
  documents: "Documents",
  agent: "Agent",
  approval: "Agent, after approval",
  a2a: "Another agent",
};
const OUTCOMES: Record<Answer["outcome"], string> = {
  done: "Answered",
  waiting: "Waited for approval",
  failed: "Failed",
  stopped: "Stopped",
};
const CELL = "border-t border-line py-2.5 pr-5 align-top";
const NUMBER = `${CELL} text-right whitespace-nowrap tabular-nums`;

export function ActivityView() {
  const [everyone, setEveryone] = useState(false);
  const [data, setData] = useState<Activity | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const request = new AbortController();
    callApi(`/activity${everyone ? "?everyone=true" : ""}`, { signal: request.signal })
      .then((response) => response.json())
      .then((loaded: Activity) => {
        setData(loaded);
        setError(null);
      })
      .catch((problem) => {
        if (request.signal.aborted) return;
        setError(problem instanceof Error ? problem.message : "Something went wrong. Try again.");
      });
    return () => request.abort();
  }, [everyone]);

  return (
    <main className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto w-full max-w-3xl px-5 py-10 sm:px-8">
        <h1 className="font-display text-4xl font-extrabold">Activity</h1>
        <p className="mt-3 max-w-xl text-soft">
          How {everyone ? "everyone's" : "your"} answers went in the last 7 days. Questions and
          answers are never stored here, and records are deleted after about 30 days.
        </p>

        {data?.can_see_everyone && (
          <label className="mt-5 flex w-fit cursor-pointer items-center gap-2.5">
            <input
              type="checkbox"
              checked={everyone}
              onChange={(event) => setEveryone(event.target.checked)}
              className="size-4 accent-ink"
            />
            Show everyone
          </label>
        )}
        {error && (
          <p role="alert" className="mt-6 text-alert">
            {error}
          </p>
        )}
        {!data && !error && <p className="waiting mt-8 text-soft">Loading activity</p>}
        {data && data.recent.length === 0 && (
          <p className="mt-8 border-t border-line pt-6">
            Nothing yet. Ask a question, and this page shows how it went.
          </p>
        )}
        {data && data.recent.length > 0 && <Details data={data} />}
      </div>
    </main>
  );
}

function Details({ data }: { data: Activity }) {
  return (
    <>
      <dl className="mt-8 grid grid-cols-2 gap-x-6 gap-y-5 border-t border-line pt-6 sm:grid-cols-3">
        <Fact name="Questions" value={data.questions.toLocaleString()} />
        <Fact name="Usual time" value={seconds(data.typical_seconds)} />
        <Fact name="Slowest 5% take" value={over(data.slow_seconds)} />
        <Fact name="Failed" value={data.failures.toLocaleString()} />
        <Fact name="Corrected by the checker" value={data.corrections.toLocaleString()} />
        <Fact
          name="AI calls"
          value={`${data.model_calls.toLocaleString()} (${data.tokens.toLocaleString()} tokens)`}
        />
      </dl>

      {data.tools.length > 0 && (
        <Table title="Tools" headings={["Tool", "Uses", "Failed", "Usual time"]}>
          {data.tools.map((tool) => (
            <tr key={tool.name}>
              <td className={CELL}>{readable(tool.name)}</td>
              <td className={NUMBER}>{tool.uses}</td>
              <td className={`${NUMBER} ${tool.failures ? "text-alert" : ""}`}>{tool.failures}</td>
              <td className={NUMBER}>{seconds(tool.typical_seconds)}</td>
            </tr>
          ))}
        </Table>
      )}

      <Table title="Latest answers" headings={["When", "What happened", "Tokens", "Time"]}>
        {data.recent.map((one) => (
          <tr key={one.at}>
            <td className={`${CELL} whitespace-nowrap`}>
              {new Date(one.at).toLocaleString(undefined, {
                day: "numeric",
                month: "short",
                hour: "numeric",
                minute: "2-digit",
              })}
            </td>
            <td className={`${CELL} w-full min-w-52`}>
              {KINDS[one.kind]}:{" "}
              <span className={one.outcome === "failed" ? "text-alert" : ""}>
                {OUTCOMES[one.outcome].toLowerCase()}
              </span>
              <span className="block text-soft">
                {[
                  one.error,
                  [...new Set(one.tools.map((tool) => readable(tool.name)))].join(", "),
                  one.check && `Check: ${one.check}`,
                ]
                  .filter(Boolean)
                  .join(". ")}
              </span>
            </td>
            <td className={NUMBER}>{(one.input_tokens + one.output_tokens).toLocaleString()}</td>
            <td className={NUMBER}>{seconds(one.seconds)}</td>
          </tr>
        ))}
      </Table>
    </>
  );
}

function Fact({ name, value }: { name: string; value: string }) {
  return (
    <div>
      <dt className="text-base text-soft">{name}</dt>
      <dd className="font-display text-xl font-bold">{value}</dd>
    </div>
  );
}

function Table({
  title,
  headings,
  children,
}: {
  title: string;
  headings: [string, string, string, string];
  children: React.ReactNode;
}) {
  // The last two columns hold numbers, and so does the second one in the table of tools.
  const isNumber = (index: number) => index > 1 || headings[index] === "Uses";
  return (
    <section className="mt-10">
      <h2 className="font-display text-xl font-bold">{title}</h2>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full text-base">
          <thead>
            <tr>
              {headings.map((heading, index) => (
                <th
                  key={heading}
                  scope="col"
                  className={`py-2 pr-5 font-normal whitespace-nowrap text-soft ${isNumber(index) ? "text-right" : "text-left"}`}
                >
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>{children}</tbody>
        </table>
      </div>
    </section>
  );
}

function readable(name: string): string {
  const words = name.replaceAll("_", " ");
  return words[0].toUpperCase() + words.slice(1);
}

function seconds(value: number | null): string {
  return value === null ? "None yet" : `${value.toFixed(1)} s`;
}

function over(value: number | null): string {
  return value === null ? "None yet" : `Over ${value.toFixed(1)} s`;
}
