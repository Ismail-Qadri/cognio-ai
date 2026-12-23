"use client";

import { ArrowDown, Menu, SquarePen, X } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { ActivityView } from "@/features/activity/activity-view";
import type { User } from "@/features/auth/auth-api";
import { DocumentsView } from "@/features/documents/documents-view";
import { useDocumentList } from "@/features/documents/use-document-list";
import { NotesView } from "@/features/notes/notes-view";
import type { Mode } from "@/lib/chat-api";
import * as store from "./chat-store";
import { Composer } from "./composer";
import { ExchangeView } from "./exchange-view";
import { Sidebar, type Page } from "./sidebar";
import { Starters } from "./starters";
import { isWriting } from "./types";

const COLUMN = "mx-auto w-full max-w-3xl px-5 sm:px-8";
const MODE_HINTS: Record<Mode, string> = {
  chat: "",
  documents: "Answers come from your documents.",
  agent: "The agent can use your documents and notes, calculate, check the weather, find places in Lucknow and search Microsoft's documentation. A second agent checks its answers.",
};
const ICON_BUTTON = "rounded-lg p-2.5 hover:bg-tint";

type Props = { user: User; onRefreshUser: () => void; onSignOut: () => void };

export function Chat({ user, onRefreshUser, onSignOut }: Props) {
  const chats = useSyncExternalStore(store.subscribe, store.getChats, store.getServerChats);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [page, setPage] = useState<Page>("chat");
  const [chosenMode, setChosenMode] = useState<Mode>("chat");
  const documents = useDocumentList(onRefreshUser);
  const [undoDelete, setUndoDelete] = useState<(() => void) | null>(null);
  const [isAtEnd, setIsAtEnd] = useState(true);
  const scroller = useRef<HTMLDivElement>(null);
  const drawer = useRef<HTMLDialogElement>(null);

  useEffect(() => store.openChatsFor(user.email, onRefreshUser), [user.email, onRefreshUser]);

  const chat = chats.find((one) => one.id === activeId);
  const writing = isWriting(chat);
  const documentCount = documents.list?.length ?? 0;
  // The last document may have been deleted since this mode was chosen.
  const mode = chosenMode === "documents" && documentCount === 0 ? "chat" : chosenMode;

  // Follow the reply as it grows, unless the reader has scrolled up.
  useEffect(() => {
    const element = scroller.current;
    if (element && isAtEnd) element.scrollTop = element.scrollHeight;
  }, [chat, isAtEnd]);

  useEffect(() => {
    if (!undoDelete) return;
    const timer = setTimeout(() => setUndoDelete(null), 8000);
    return () => clearTimeout(timer);
  }, [undoDelete]);

  function handleScroll() {
    const element = scroller.current;
    if (!element) return;
    setIsAtEnd(element.scrollHeight - element.scrollTop - element.clientHeight < 80);
  }

  function open(id: string | null) {
    setPage("chat");
    setActiveId(id);
    setIsAtEnd(true);
    drawer.current?.close();
  }

  function ask(question: string) {
    setIsAtEnd(true);
    setActiveId(store.ask(question, mode, chat?.id));
  }

  function deleteChat(id: string) {
    const undo = store.remove(id);
    setUndoDelete(() => undo);
    drawer.current?.close();
  }

  function openPage(next: Page) {
    setPage(next);
    drawer.current?.close();
  }

  const sidebar = (
    <Sidebar
      chats={chats}
      activeId={page === "chat" ? (chat?.id ?? null) : null}
      user={user}
      documentCount={documentCount}
      page={page}
      onOpenPage={openPage}
      onOpen={open}
      onDelete={deleteChat}
      onSignOut={onSignOut}
    />
  );
  const composer = (
    <>
      <Composer
        key={chat?.id ?? "new"}
        isWriting={writing}
        documentCount={documentCount}
        mode={mode}
        onModeChange={setChosenMode}
        onAsk={ask}
        onStop={() => chat && store.stop(chat.id)}
      />
      <p className="mt-2 px-1 text-sm text-soft">
        {MODE_HINTS[mode]} AI can be wrong, so check important answers. Don&apos;t enter private or company
        information.
      </p>
    </>
  );

  return (
    <div className="flex h-dvh">
      <aside className="hidden border-r border-line w-72 shrink-0 md:block">{sidebar}</aside>

      <dialog
        ref={drawer}
        aria-label="Menu"
        onClick={(event) => event.target === drawer.current && drawer.current.close()}
        className="drawer m-0 h-dvh max-h-none w-72 max-w-[85vw] md:hidden"
      >
        {sidebar}
        <button
          type="button"
          onClick={() => drawer.current?.close()}
          aria-label="Close menu"
          className="absolute top-3.5 right-3 rounded-lg p-2.5 text-ink hover:bg-tint"
        >
          <X size={20} aria-hidden />
        </button>
      </dialog>

      <div className="relative flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-line px-2 py-1.5 md:hidden">
          <button
            type="button"
            onClick={() => drawer.current?.showModal()}
            aria-label="Open menu"
            className={ICON_BUTTON}
          >
            <Menu size={22} aria-hidden />
          </button>
          <p className="font-display text-lg font-extrabold">Cognio AI</p>
          <button
            type="button"
            onClick={() => open(null)}
            aria-label="New chat"
            className={ICON_BUTTON}
          >
            <SquarePen size={20} aria-hidden />
          </button>
        </header>

        {page === "activity" ? (
          <ActivityView />
        ) : page === "notes" ? (
          <NotesView />
        ) : page === "documents" ? (
          <DocumentsView
            documents={documents}
            onAsk={() => {
              setChosenMode("documents");
              open(null);
            }}
          />
        ) : chat ? (
          <>
            <main
              ref={scroller}
              onScroll={handleScroll}
              className="min-h-0 flex-1 overflow-y-auto"
            >
              <div className={COLUMN}>
                {chat.exchanges.map((exchange, index) => (
                  <ExchangeView
                    key={exchange.id}
                    exchange={exchange}
                    onDecide={
                      writing ? undefined : (approved) => store.decide(chat.id, exchange, approved)
                    }
                    onAskAgain={
                      index === chat.exchanges.length - 1
                        ? () => store.askAgain(chat.id)
                        : undefined
                    }
                  />
                ))}
              </div>
            </main>
            <footer className={`${COLUMN} relative pt-2 pb-4`}>
              {!isAtEnd && (
                <button
                  type="button"
                  onClick={() => setIsAtEnd(true)}
                  className="absolute -top-12 left-1/2 flex -translate-x-1/2 items-center gap-1.5 rounded-full border border-line bg-sheet px-4 py-1.5 text-base font-bold hover:bg-tint"
                >
                  <ArrowDown size={16} aria-hidden />
                  Latest
                </button>
              )}
              {composer}
            </footer>
          </>
        ) : (
          <main className="min-h-0 flex-1 overflow-y-auto">
            <div className={`${COLUMN} flex min-h-full flex-col justify-center py-10`}>
              <h1 className="mb-7 font-display text-4xl leading-[1.05] font-extrabold sm:text-[3.5rem]">
                What do you want to understand?
              </h1>
              {composer}
              <div className="mt-9">
                <Starters onAsk={ask} />
              </div>
            </div>
          </main>
        )}

        {undoDelete && (
          <div
            role="status"
            className="absolute top-4 left-1/2 flex -translate-x-1/2 items-center gap-4 rounded-lg bg-ink py-2 pr-2 pl-4 text-base whitespace-nowrap text-paper"
          >
            Chat deleted
            <button
              type="button"
              onClick={() => {
                undoDelete();
                setUndoDelete(null);
              }}
              className="rounded-md px-3 py-1 font-bold underline"
            >
              Undo
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
