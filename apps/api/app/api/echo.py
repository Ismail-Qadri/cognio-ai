from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(tags=["echo"])


class EchoRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)


class EchoResponse(BaseModel):
    prompt: str
    character_count: int


@router.post("/echo")
async def echo(body: EchoRequest) -> EchoResponse:
    return EchoResponse(prompt=body.prompt, character_count=len(body.prompt))
