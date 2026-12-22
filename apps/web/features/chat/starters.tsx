const STARTERS = [
  {
    title: "Learn a concept",
    question: "Explain how RAG works to a frontend engineer, with a simple example",
  },
  {
    title: "Get help with code",
    question: "Write a debounce hook in React with TypeScript and explain each part",
  },
  {
    title: "Compare options",
    question: "Compare REST and GraphQL in a table, then say when to use each",
  },
  {
    title: "Practise for an interview",
    question: "Ask me one AI engineering interview question, then wait for my answer",
  },
];

export function Starters({ onAsk }: { onAsk: (question: string) => void }) {
  return (
    <ul className="grid gap-x-8 sm:grid-cols-2">
      {STARTERS.map(({ title, question }) => (
        <li key={title} className="border-t border-line">
          <button
            type="button"
            onClick={() => onAsk(question)}
            className="group h-full w-full py-4 text-left"
          >
            <span className="block font-bold group-hover:underline">
              {title}
            </span>
            <span className="mt-0.5 block text-base leading-snug text-soft">{question}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}
