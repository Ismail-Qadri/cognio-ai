import { useCallback, useEffect, useState } from "react";

import { fetchGoogleClientId, signInWithGoogle } from "./auth-api";
import { GoogleButton } from "./google-button";

export function SignIn({ onSignedIn }: { onSignedIn: () => void }) {
  const [clientId, setClientId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  const showError = useCallback((problem: unknown) => {
    setError(problem instanceof Error ? problem.message : "Sign-in failed. Try again.");
  }, []);

  useEffect(() => {
    let isCurrent = true;
    fetchGoogleClientId()
      .then((id) => isCurrent && setClientId(id))
      .catch((problem) => isCurrent && showError(problem));
    return () => {
      isCurrent = false;
    };
  }, [attempt, showError]);

  const handleCredential = useCallback(
    async (credential: string) => {
      setError(null);
      try {
        await signInWithGoogle(credential);
        onSignedIn();
      } catch (problem) {
        showError(problem);
      }
    },
    [onSignedIn, showError],
  );

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-xl flex-col justify-center px-6 py-12">
      <h1 className="flex items-center gap-3 font-display text-5xl font-extrabold sm:text-6xl">
        Cognio AI
        <span className="h-[0.7em] w-[0.32em] bg-ink" aria-hidden />
      </h1>
      <p className="mt-5 max-w-md text-xl leading-snug">
        Ask questions, get clear answers, and keep your chats together.
      </p>

      <div className="mt-9">
        {clientId ? (
          <GoogleButton
            key={attempt}
            clientId={clientId}
            onCredential={handleCredential}
            onError={showError}
          />
        ) : (
          !error && <p className="waiting text-soft">Loading sign-in</p>
        )}
        {error && (
          <div role="alert" className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1">
            <p className="text-alert">{error}</p>
            {!clientId && (
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  setAttempt(attempt + 1);
                }}
                className="font-bold underline"
              >
                Try again
              </button>
            )}
          </div>
        )}
      </div>

      <p className="mt-9 max-w-md border-t border-line pt-5 text-base text-soft">
        Cognio AI is invite-only for now. It uses your name and email to sign you in. Your questions
        go to Google&apos;s Gemini, which may use them to improve its products.
      </p>
    </main>
  );
}
