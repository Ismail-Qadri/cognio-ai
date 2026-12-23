import { Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { callApi } from "@/lib/api";

type Note = { id: string; title: string; content: string; created_at: string };

export function NotesView() {
  // null means the notes haven't loaded yet.
  const [notes, setNotes] = useState<Note[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmingId, setConfirmingId] = useState<string | null>(null);

  const showError = (problem: unknown) =>
    setError(problem instanceof Error ? problem.message : "Something went wrong. Try again.");

  const load = useCallback(() => {
    callApi("/notes")
      .then((response) => response.json())
      .then((loaded: Note[]) => {
        setNotes(loaded);
        setError(null);
      })
      .catch(showError);
  }, []);

  useEffect(load, [load]);

  async function remove(id: string) {
    setConfirmingId(null);
    try {
      await callApi(`/notes/${id}`, { method: "DELETE" });
      setNotes((current) => current?.filter((note) => note.id !== id) ?? null);
      setError(null);
    } catch (problem) {
      showError(problem);
    }
  }

  return (
    <main className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto w-full max-w-3xl px-5 py-10 sm:px-8">
        <h1 className="font-display text-4xl font-extrabold">Notes</h1>
        <p className="mt-3 max-w-xl text-soft">
          Ask the agent to save something, and it appears here after you approve it.
        </p>

        {error && (
          <div role="alert" className="mt-6 flex flex-wrap items-center gap-x-4">
            <p className="text-alert">{error}</p>
            {notes === null && (
              <button type="button" onClick={load} className="font-bold underline">
                Try again
              </button>
            )}
          </div>
        )}
        {notes === null && !error && <p className="waiting mt-8 text-soft">Loading notes</p>}
        {notes?.length === 0 && (
          <p className="mt-8 border-t border-line pt-6">
            No notes yet. Choose Agent and try “Save a note with three tips for learning RAG”.
          </p>
        )}

        <ul className="mt-8">
          {notes?.map((note) => (
            <li key={note.id} className="border-t border-line py-6">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="font-display text-xl font-bold wrap-anywhere">{note.title}</h2>
                  <p className="text-sm text-soft">
                    {new Date(note.created_at).toLocaleDateString(undefined, { dateStyle: "long" })}
                  </p>
                </div>
                {confirmingId === note.id ? (
                  <span className="flex shrink-0 gap-1">
                    <button
                      type="button"
                      onClick={() => remove(note.id)}
                      className="rounded-lg px-3 py-2 font-bold text-alert hover:bg-tint"
                    >
                      Delete
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmingId(null)}
                      className="rounded-lg px-3 py-2 hover:bg-tint"
                    >
                      Keep
                    </button>
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmingId(note.id)}
                    aria-label={`Delete note: ${note.title}`}
                    className="shrink-0 rounded-lg p-2.5 text-soft hover:bg-tint hover:text-ink"
                  >
                    <Trash2 size={18} aria-hidden />
                  </button>
                )}
              </div>
              <div className="answer mt-3 wrap-anywhere">
                <Markdown remarkPlugins={[remarkGfm]}>{note.content}</Markdown>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </main>
  );
}
