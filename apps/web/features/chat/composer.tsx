import { ArrowUp, Square } from "lucide-react";
import { useState, type FormEvent, type KeyboardEvent } from "react";

const MAX_LENGTH = 4000;

type Props = { isWriting: boolean; onAsk: (question: string) => void; onStop: () => void };

export function Composer({ isWriting, onAsk, onStop }: Props) {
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
      <div className="flex items-center justify-between gap-3 pl-3">
        <p className="text-sm text-soft">
          {remaining <= 500 ? (
            `${remaining} characters left`
          ) : (
            <span className="hidden sm:inline">Shift + Enter for a new line</span>
          )}
        </p>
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
