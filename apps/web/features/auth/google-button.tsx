import { useEffect, useRef } from "react";

const SCRIPT_URL = "https://accounts.google.com/gsi/client";

type GoogleAccounts = {
  accounts: {
    id: {
      initialize: (options: {
        client_id: string;
        callback: (response: { credential: string }) => void;
      }) => void;
      renderButton: (parent: HTMLElement, options: Record<string, string | number>) => void;
    };
  };
};

declare global {
  interface Window {
    google?: GoogleAccounts;
  }
}

let loading: Promise<GoogleAccounts> | null = null;

function loadGoogle(): Promise<GoogleAccounts> {
  loading ??= new Promise((resolve, reject) => {
    const fail = () => {
      loading = null; // Lets the next attempt load it again.
      reject(new Error("Couldn't load Google sign-in. Turn off any ad blocker, then refresh the page."));
    };
    const script = document.createElement("script");
    script.src = SCRIPT_URL;
    script.onload = () => (window.google ? resolve(window.google) : fail());
    script.onerror = fail;
    document.head.append(script);
  });
  return loading;
}

type Props = {
  clientId: string;
  onCredential: (credential: string) => void;
  onError: (error: unknown) => void;
};

/** Google draws this button itself, and gives us a signed ID token after sign-in. */
export function GoogleButton({ clientId, onCredential, onError }: Props) {
  const holder = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let isCurrent = true;
    loadGoogle()
      .then((google) => {
        if (!isCurrent || !holder.current) return;
        google.accounts.id.initialize({
          client_id: clientId,
          callback: (response) => onCredential(response.credential),
        });
        holder.current.replaceChildren();
        google.accounts.id.renderButton(holder.current, {
          type: "standard",
          theme: "outline",
          size: "large",
          text: "signin_with",
          width: 280,
        });
      })
      .catch((error) => isCurrent && onError(error));
    return () => {
      isCurrent = false;
    };
  }, [clientId, onCredential, onError]);

  // Google's button has a light background, so its frame must not switch to dark.
  return <div ref={holder} className="min-h-11 scheme-light" />;
}
