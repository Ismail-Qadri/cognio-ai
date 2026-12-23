import type { Source } from "@/lib/chat-api";
import { citedNumbers } from "./types";

/** Lists the sources that the answer cites, so a reader can check them. */
export function Sources({ answer, sources }: { answer: string; sources: Source[] }) {
  const numbers = citedNumbers(answer);
  const cited = sources
    .map((source, index) => ({ ...source, number: index + 1 }))
    .filter(({ number }) => numbers.has(number));

  if (cited.length === 0) {
    return answer && <p className="mt-4 text-soft">This answer doesn&apos;t cite your documents.</p>;
  }

  return (
    <section aria-label="Sources" className="mt-6 rounded-lg border border-line text-base">
      {cited.map(({ number, document, page, text }) => (
        <details key={number} className="border-t border-line first:border-t-0">
          <summary className="cursor-pointer px-4 py-2.5 hover:bg-tint">
            [{number}] <span className="font-bold">{document}</span>
            {page && <span className="text-soft">, page {page}</span>}
          </summary>
          <p className="max-h-64 overflow-y-auto px-4 pt-1 pb-4 whitespace-pre-wrap text-soft">
            {text}
          </p>
        </details>
      ))}
    </section>
  );
}
