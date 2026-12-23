import { Check, X } from "lucide-react";

import type { Step } from "@/lib/chat-api";

/** Shows each tool the agent used. Opening a step shows exactly what came back. */
export function Steps({ steps, isWriting }: { steps: Step[]; isWriting: boolean }) {
  return (
    <ol aria-label="What the agent did" className="mb-5 space-y-1 border-l-2 border-line pl-4 text-base">
      {steps.map((step) => {
        const isRunning = step.status === "running";
        return (
          <li key={step.id}>
            {isRunning ? (
              <p className={isWriting ? "waiting text-soft" : "text-soft"}>
                {step.label}
                {!isWriting && " (stopped)"}
              </p>
            ) : (
              <details>
                <summary className="flex cursor-pointer items-start gap-2 text-soft hover:text-ink">
                  {step.status === "done" ? (
                    <Check size={16} className="mt-1 shrink-0" aria-label="Done" />
                  ) : (
                    <X size={16} className="mt-1 shrink-0 text-alert" aria-label="Didn't work" />
                  )}
                  <span className="wrap-anywhere">{step.label}</span>
                </summary>
                <p className="mt-1 mb-3 ml-6 max-h-60 overflow-y-auto rounded-md bg-tint px-3 py-2 wrap-anywhere whitespace-pre-wrap">
                  {step.detail}
                </p>
              </details>
            )}
          </li>
        );
      })}
    </ol>
  );
}
