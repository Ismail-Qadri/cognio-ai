from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from app.activity.store import ActivityStore, Summary
from app.auth.dependencies import CurrentUser
from app.core.config import Settings, get_settings

router = APIRouter(prefix="/activity", tags=["activity"])


def get_activity_store(request: Request) -> ActivityStore:
    return request.app.state.activity_store


Activity = Annotated[ActivityStore, Depends(get_activity_store)]


class ActivityPage(Summary):
    can_see_everyone: bool


@router.get("")
async def show_activity(
    user: CurrentUser,
    store: Activity,
    settings: Annotated[Settings, Depends(get_settings)],
    everyone: bool = False,
) -> ActivityPage:
    is_owner = settings.is_owner(user.email)
    if everyone and not is_owner:
        raise HTTPException(403, "Only the owner can see everyone's activity.")
    summary = await store.summary(None if everyone else user.email)
    return ActivityPage(**summary.model_dump(), can_see_everyone=is_owner)
