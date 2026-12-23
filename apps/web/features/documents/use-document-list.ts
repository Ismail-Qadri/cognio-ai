import { useCallback, useEffect, useState } from "react";

import {
  deleteDocument,
  fetchDocuments,
  uploadDocument,
  type UserDocument,
} from "./documents-api";

const MAX_BYTES = 4_000_000;

export type DocumentList = ReturnType<typeof useDocumentList>;

function messageFrom(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong. Try again.";
}

/** onUsed is called after a document is added, because that counts as a message. */
export function useDocumentList(onUsed: () => void) {
  // null means the list hasn't loaded yet.
  const [list, setList] = useState<UserDocument[] | null>(null);
  const [adding, setAdding] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    fetchDocuments()
      .then((documents) => {
        setList(documents);
        setError(null);
      })
      .catch((problem) => setError(messageFrom(problem)));
  }, []);

  useEffect(load, [load]);

  async function add(file: File) {
    setError(null);
    if (file.size > MAX_BYTES) {
      setError(`${file.name} is larger than 4 MB.`);
      return;
    }
    setAdding(file.name);
    try {
      const added = await uploadDocument(file);
      setList((current) => [added, ...(current ?? [])]);
    } catch (problem) {
      setError(messageFrom(problem));
    } finally {
      setAdding(null);
      onUsed();
    }
  }

  async function remove(id: string) {
    setError(null);
    try {
      await deleteDocument(id);
      setList((current) => current?.filter((one) => one.id !== id) ?? null);
    } catch (problem) {
      setError(messageFrom(problem));
    }
  }

  return { list, adding, error, load, add, remove };
}
