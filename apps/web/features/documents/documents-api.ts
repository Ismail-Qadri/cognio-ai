import { callApi } from "@/lib/api";

export type UserDocument = { id: string; name: string; created_at: string };

export async function fetchDocuments(): Promise<UserDocument[]> {
  return (await callApi("/documents")).json();
}

export async function uploadDocument(file: File): Promise<UserDocument> {
  const body = new FormData();
  body.append("file", file);
  return (await callApi("/documents", { method: "POST", body })).json();
}

export async function deleteDocument(id: string): Promise<void> {
  await callApi(`/documents/${id}`, { method: "DELETE" });
}
