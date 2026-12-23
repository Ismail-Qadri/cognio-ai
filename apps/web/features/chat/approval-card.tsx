import type { Approval } from "@/lib/chat-api";

type Props = { approval: Approval; onDecide?: (approved: boolean) => void };

/** Shows exactly what the agent will do, because the reader is the last check. */
export function ApprovalCard({ approval, onDecide }: Props) {
  const button = "rounded-lg px-4 py-2 font-bold disabled:cursor-not-allowed disabled:opacity-50";

  return (
    <section aria-label="Approval needed" className="mt-5 rounded-xl border-2 border-primary p-5">
      <p className="font-bold">The agent needs your approval. Check it before you decide.</p>
      {approval.actions.map(({ label, preview }, index) => (
        <div key={index} className="mt-4">
          <p className="wrap-anywhere">{label}</p>
          <p className="mt-2 max-h-72 overflow-y-auto rounded-md bg-tint px-4 py-3 wrap-anywhere whitespace-pre-wrap">
            {preview}
          </p>
        </div>
      ))}
      <div className="mt-5 flex flex-wrap gap-2">
        <button
          type="button"
          disabled={!onDecide}
          onClick={() => onDecide?.(true)}
          className={`${button} bg-primary text-on-primary`}
        >
          Approve
        </button>
        <button
          type="button"
          disabled={!onDecide}
          onClick={() => onDecide?.(false)}
          className={`${button} border border-line hover:bg-tint`}
        >
          Don&apos;t allow
        </button>
      </div>
    </section>
  );
}
