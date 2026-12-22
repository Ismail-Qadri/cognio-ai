"use client";

import { useCallback, useEffect, useState } from "react";

import { Chat } from "@/features/chat/chat";
import { fetchUser, signOut, type User } from "./auth-api";
import { SignIn } from "./sign-in";

/** Shows the app to people who are signed in, and the sign-in screen to everyone else. */
export function AuthGate() {
  // undefined means we don't know yet, and null means nobody is signed in.
  const [user, setUser] = useState<User | null | undefined>(undefined);

  const [isSlow, setIsSlow] = useState(false);

  // The free server sleeps when nobody uses it, so the first visit can take a while.
  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), 4000);
    return () => clearTimeout(timer);
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      setUser(await fetchUser());
    } catch {
      // The server is unreachable. Keep someone who is signed in where they are.
      setUser((current) => current ?? null);
    }
  }, []);

  useEffect(() => {
    // The state only changes after the server replies, not while the effect runs.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refreshUser();
  }, [refreshUser]);

  async function handleSignOut() {
    try {
      await signOut();
      setUser(null);
    } catch {
      window.alert("Couldn't sign out. Check your connection, then try again.");
    }
  }

  if (user === undefined) {
    return (
      <p role="status" className="waiting p-6 text-soft">
        {isSlow ? "Waking up the server, which can take a minute" : "Loading Cognio AI"}
      </p>
    );
  }
  if (user === null) return <SignIn onSignedIn={refreshUser} />;
  return <Chat user={user} onRefreshUser={refreshUser} onSignOut={handleSignOut} />;
}
