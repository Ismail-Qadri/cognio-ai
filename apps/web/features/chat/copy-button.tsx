import { Check, Copy } from "lucide-react";
import { useEffect, useState } from "react";

type Props = { getText: () => string; label: string; className: string };

export function CopyButton({ getText, label, className }: Props) {
  const [result, setResult] = useState<"copied" | "failed" | null>(null);

  useEffect(() => {
    if (!result) return;
    const timer = setTimeout(() => setResult(null), 2000);
    return () => clearTimeout(timer);
  }, [result]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(getText());
      setResult("copied");
    } catch {
      setResult("failed");
    }
  }

  const Icon = result === "copied" ? Check : Copy;

  return (
    <button type="button" onClick={copy} className={className}>
      <Icon size={16} aria-hidden />
      <span aria-live="polite">
        {result === "copied" ? "Copied" : result === "failed" ? "Couldn't copy" : label}
      </span>
    </button>
  );
}
