import { FileText, Trash2, Upload } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";

import type { DocumentList } from "./use-document-list";

const MAX_DOCUMENTS = 10;

export function DocumentsView({
  documents,
  onAsk,
}: {
  documents: DocumentList;
  onAsk: () => void;
}) {
  const { list, adding, error, load, add, remove } = documents;
  const [isDragging, setIsDragging] = useState(false);
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const isFull = (list?.length ?? 0) >= MAX_DOCUMENTS;
  const canAdd = list !== null && !adding && !isFull;

  function addFirst(files: FileList | null) {
    if (canAdd && files?.[0]) void add(files[0]);
  }

  function handleDrop(event: DragEvent) {
    event.preventDefault();
    setIsDragging(false);
    addFirst(event.dataTransfer.files);
  }

  return (
    <main className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto w-full max-w-3xl px-5 py-10 sm:px-8">
        <h1 className="font-display text-4xl font-extrabold">Documents</h1>
        <p className="mt-3 max-w-xl text-soft">
          Add a document, then ask about it. Answers show where they came from.
        </p>

        <div
          onDragOver={(event) => {
            event.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          className={`mt-7 rounded-xl border-2 border-dashed p-6 ${isDragging ? "border-primary bg-tint" : "border-line"}`}
        >
          <input
            ref={picker}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            className="hidden"
            onChange={(event) => {
              addFirst(event.target.files);
              event.target.value = ""; // Lets the same file be chosen again.
            }}
          />
          <button
            type="button"
            disabled={!canAdd}
            onClick={() => picker.current?.click()}
            className="flex items-center gap-2 rounded-lg bg-primary px-4 py-2 font-bold text-on-primary disabled:cursor-not-allowed disabled:bg-tint disabled:text-soft"
          >
            <Upload size={18} aria-hidden />
            Add document
          </button>
          <p role="status" className="mt-3 text-base text-soft">
            {adding ? (
              <span className="waiting wrap-anywhere">Reading {adding}</span>
            ) : isFull ? (
              `You have ${MAX_DOCUMENTS} documents, which is the limit. Delete one to add another.`
            ) : (
              "PDF, Word (.docx), TXT or MD, up to 4 MB and about 25 full pages. Adding one uses one message."
            )}
          </p>
        </div>

        {error && (
          <div role="alert" className="mt-4 flex flex-wrap items-center gap-x-4">
            <p className="text-alert">{error}</p>
            {list === null && (
              <button type="button" onClick={load} className="font-bold underline">
                Try again
              </button>
            )}
          </div>
        )}

        {list === null && !error && <p className="waiting mt-8 text-soft">Loading documents</p>}

        {list && list.length > 0 && (
          <>
            <ul className="mt-8 border-t border-line">
              {list.map((document) => (
                <li
                  key={document.id}
                  className="flex min-h-14 items-center gap-3 border-b border-line py-1.5"
                >
                  <FileText size={18} className="shrink-0 text-soft" aria-hidden />
                  <span className="min-w-0 flex-1 truncate" title={document.name}>
                    {document.name}
                  </span>
                  {confirmingId === document.id ? (
                    <span className="flex shrink-0 gap-1">
                      <button
                        type="button"
                        onClick={() => {
                          setConfirmingId(null);
                          void remove(document.id);
                        }}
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
                      onClick={() => setConfirmingId(document.id)}
                      aria-label={`Delete ${document.name}`}
                      className="shrink-0 rounded-lg p-2.5 text-soft hover:bg-tint hover:text-ink"
                    >
                      <Trash2 size={18} aria-hidden />
                    </button>
                  )}
                </li>
              ))}
            </ul>
            <button
              type="button"
              onClick={onAsk}
              className="mt-6 rounded-lg border border-line px-4 py-2 font-bold hover:bg-tint"
            >
              Ask about my documents
            </button>
          </>
        )}

        <p className="mt-10 text-sm text-soft">
          Don&apos;t add private or company documents. Their text is stored in the Cognio AI
          database and sent to Google&apos;s Gemini, which may use it to improve its products.
        </p>
      </div>
    </main>
  );
}
