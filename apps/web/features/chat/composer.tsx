import { ArrowUp, Square } from "lucide-react";
import { useState, type FormEvent, type KeyboardEvent } from "react";

import type { Mode } from "@/lib/chat-api";

const MAX_LENGTH = 4000;

const MODES: { value: Mode; name: string }[] = [
  { value: "chat", name: "Chat" },
  { value: "documents", name: "Documents" },
  { value: "agent", name: "Agent" },
];

type Props = {
  isWriting: boolean;
  documentCount: number;
  mode: Mode;
  onModeChange: (mode: Mode) => void;
  onAsk: (question: string) => void;
  onStop: () => void;
};

export function Composer({
  isWriting,
  documentCount,
  mode,
  onModeChange,
  onAsk,
  onStop,
}: Props) {
  const [text, setText] = useState("");
  const question = text.trim();
  const remaining = MAX_LENGTH - text.length;

  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (!question || isWriting) return;
    onAsk(question);
    setText("");
  }

  function handleKeyDown(event: KeyboardEvent) {
    // isComposing is true while someone is still building a character, for example in Hindi or Arabic.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  const button = "flex shrink-0 items-center gap-1.5 rounded-lg px-4 py-2 font-bold";

  return (
    <form
      onSubmit={submit}
      className="rounded-2xl border-2 border-line bg-sheet p-2 focus-within:border-primary"
    >
      <label htmlFor="question" className="sr-only">
        Your question
      </label>
      <textarea
        id="question"
        autoFocus
        rows={1}
        value={text}
        maxLength={MAX_LENGTH}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="Ask a question"
        className="field-sizing-content block max-h-52 w-full resize-none px-3 pt-2 pb-1 placeholder:text-soft focus:outline-none"
      />
      <div className="flex items-center justify-between gap-2 pl-1">
        <div className="flex flex-wrap items-center gap-x-4 text-sm text-soft">
          <fieldset className="flex gap-0.5">
            <legend className="sr-only">How to answer</legend>
            {MODES.filter(({ value }) => value !== "documents" || documentCount > 0).map(
              ({ value, name }) => (
                <label
                  key={value}
                  className="cursor-pointer rounded-md px-2.5 py-1.5 hover:text-ink has-checked:bg-tint has-checked:font-bold has-checked:text-ink has-focus-visible:outline-2 has-focus-visible:outline-ink"
                >
                  <input
                    type="radio"
                    name="mode"
                    value={value}
                    checked={mode === value}
                    onChange={() => onModeChange(value)}
                    className="sr-only"
                  />
                  {name}
                </label>
              ),
            )}
          </fieldset>
          {remaining <= 500 && <p>{remaining} characters left</p>}
        </div>
        {isWriting ? (
          <button type="button" onClick={onStop} className={`${button} border border-line bg-tint text-ink`}>
            <Square size={14} fill="currentColor" aria-hidden />
            Stop
          </button>
        ) : (
          <button
            type="submit"
            disabled={!question}
            className={`${button} bg-primary text-on-primary disabled:cursor-not-allowed disabled:bg-tint disabled:text-soft`}
          >
            <ArrowUp size={18} aria-hidden />
            Ask
          </button>
        )}
      </div>
    </form>
  );
}
