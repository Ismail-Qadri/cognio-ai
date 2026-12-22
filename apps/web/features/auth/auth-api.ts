import { ApiError, callApi, postJson } from "@/lib/api";

export type User = {
  email: string;
  name: string;
  messages_left: number;
  daily_messages: number;
};

/** Returns null when nobody is signed in. */
export async function fetchUser(): Promise<User | null> {
  try {
    return await (await callApi("/auth/me")).json();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

export async function fetchGoogleClientId(): Promise<string> {
  return (await (await callApi("/auth/config")).json()).google_client_id;
}

export async function signInWithGoogle(credential: string): Promise<void> {
  await postJson("/auth/google", { credential });
}

export async function signOut(): Promise<void> {
  await callApi("/auth/sign-out", { method: "POST" });
}
