import { Activity, FileText, LogOut, NotebookPen, SquarePen, Trash2 } from "lucide-react";
import type { ReactNode } from "react";

import type { User } from "@/features/auth/auth-api";
import { ThemeToggle } from "./theme-toggle";
import { chatTitle, isWriting, type Chat } from "./types";

export type Page = "chat" | "documents" | "notes" | "activity";

type Props = {
  chats: Chat[];
  activeId: string | null;
  user: User;
  documentCount: number;
  page: Page;
  onOpenPage: (page: Page) => void;
  onOpen: (id: string | null) => void;
  onDelete: (id: string) => void;
  onSignOut: () => void;
};

const ROW = "flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left hover:bg-tint";

export function Sidebar({
  chats,
  activeId,
  user,
  documentCount,
  page,
  onOpenPage,
  onOpen,
  onDelete,
  onSignOut,
}: Props) {
  return (
    <div className="flex h-full flex-col bg-rail p-3 text-base text-ink">
      <p className="flex items-center gap-2 px-3 pt-2 pb-5 font-display text-xl font-extrabold">
        Cognio AI
        <span className="h-4 w-2 bg-ink" aria-hidden />
      </p>

      <button
        type="button"
        onClick={() => onOpen(null)}
        className="flex items-center gap-2.5 rounded-lg bg-primary px-3 py-2 font-bold text-on-primary hover:opacity-90"
      >
        <SquarePen size={18} aria-hidden />
        New chat
      </button>
      <PageButton page="documents" current={page} onOpen={onOpenPage}>
        <FileText size={18} aria-hidden />
        Documents
        {documentCount > 0 && <span className="ml-auto text-soft">{documentCount}</span>}
      </PageButton>
      <PageButton page="notes" current={page} onOpen={onOpenPage}>
        <NotebookPen size={18} aria-hidden />
        Notes
      </PageButton>
      <PageButton page="activity" current={page} onOpen={onOpenPage}>
        <Activity size={18} aria-hidden />
        Activity
      </PageButton>

      <nav aria-label="Your chats" className="mt-4 min-h-0 flex-1 border-t border-line pt-4 overflow-y-auto">
        {chats.length === 0 ? (
          <p className="px-3 text-soft">Your chats will be saved here, in this browser.</p>
        ) : (
          <ul className="space-y-0.5">
            {chats.map((chat) => {
              const title = chatTitle(chat);
              const isActive = chat.id === activeId;
              return (
                <li
                  key={chat.id}
                  className={`group flex items-center rounded-lg hover:bg-tint ${isActive ? "bg-tint" : ""}`}
                >
                  <button
                    type="button"
                    onClick={() => onOpen(chat.id)}
                    aria-current={isActive ? "page" : undefined}
                    title={title}
                    className="min-w-0 flex-1 truncate rounded-lg py-2 pl-3 text-left focus-visible:-outline-offset-2"
                  >
                    {title}
                  </button>
                  {isWriting(chat) && (
                    <span className="mx-1 h-3.5 w-1.5 shrink-0 bg-ink">
                      <span className="sr-only">Writing an answer</span>
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={() => onDelete(chat.id)}
                    aria-label={`Delete chat: ${title}`}
                    className="shrink-0 rounded-lg p-2.5 text-soft hover:text-ink focus-visible:opacity-100 focus-visible:-outline-offset-2 md:opacity-0 md:group-hover:opacity-100"
                  >
                    <Trash2 size={16} aria-hidden />
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </nav>

      <div className="border-t border-line pt-3">
        <ThemeToggle className={ROW} />
        <button type="button" onClick={onSignOut} className={ROW}>
          <LogOut size={18} aria-hidden />
          Sign out
        </button>
        <div className="px-3 pt-3 pb-1 text-sm text-soft">
          <p className="truncate" title={user.email}>
            {user.email}
          </p>
          <p>
            {user.messages_left} of {user.daily_messages} messages left today
          </p>
        </div>
      </div>
    </div>
  );
}

function PageButton({
  page,
  current,
  onOpen,
  children,
}: {
  page: Page;
  current: Page;
  onOpen: (page: Page) => void;
  children: ReactNode;
}) {
  const isCurrent = page === current;
  return (
    <button
      type="button"
      onClick={() => onOpen(page)}
      aria-current={isCurrent ? "page" : undefined}
      className={`${ROW} mt-1 ${isCurrent ? "bg-tint" : ""}`}
    >
      {children}
    </button>
  );
}
