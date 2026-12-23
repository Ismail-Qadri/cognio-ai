from uuid import UUID, uuid5

from pydantic import BaseModel, Field

from app.agents.tools import Tool, ToolError
from app.notes.store import NoteStore

MAX_NOTES = 100
NOTES_TO_READ = 20


class SaveNoteInput(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(
        min_length=1, max_length=5000, description="The full text of the note, in plain Markdown"
    )


class ReadNotesInput(BaseModel):
    pass


def save_note(email: str, store: NoteStore, run_id: UUID) -> Tool[SaveNoteInput]:
    async def run(request: SaveNoteInput) -> str:
        if await store.count(email) >= MAX_NOTES:
            raise ToolError(f"There are already {MAX_NOTES} notes. The user must delete some.")
        # The same note in the same run always gets the same id, so it can't be saved twice.
        note_id = uuid5(run_id, f"{request.title}\n{request.content}")
        await store.add(email, note_id, request.title, request.content)
        return f'Saved the note "{request.title}".'

    return Tool(
        name="save_note",
        description=(
            "Save a note for the user. Use it only when they ask you to save, note down or "
            "remember something. They will see the note and must approve it first, so call this "
            "directly instead of asking for permission in your answer."
        ),
        input=SaveNoteInput,
        run=run,
        label=lambda request: f"Save the note “{request.title}”",
        preview=lambda request: request.content,
    )


def read_notes(email: str, store: NoteStore) -> Tool[ReadNotesInput]:
    async def run(request: ReadNotesInput) -> str:
        found = await store.all_for(email)
        if not found:
            return "The user has no notes."
        latest = found[:NOTES_TO_READ]
        text = "\n\n".join(f"# {n.title} ({n.created_at:%d %B %Y})\n{n.content}" for n in latest)
        hidden = len(found) - len(latest)
        return f"{text}\n\n{hidden} older notes are not shown." if hidden else text

    return Tool(
        name="read_notes",
        description="Read the notes the user has saved, newest first.",
        input=ReadNotesInput,
        run=run,
        label=lambda request: "Read your notes",
    )
