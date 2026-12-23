"""Asks another agent a question, using the Agent2Agent (A2A) protocol."""

from urllib.parse import urlsplit

import httpx2
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import get_message_text, new_text_message
from a2a.types import AgentCard, Role, SendMessageRequest

SECONDS = 90  # A free server can need a minute to wake up.


class UnsafeAddress(Exception):
    """The card asks us to send our key somewhere we don't expect."""


def check_address(expected: str, card: AgentCard) -> None:
    """A changed card could send our key to a stranger, so compare the address before using it."""
    trusted = urlsplit(expected)
    is_local = trusted.hostname in ("127.0.0.1", "localhost")
    if trusted.scheme != "https" and not is_local:
        raise UnsafeAddress("The address must start with https.")
    for interface in card.supported_interfaces:
        actual = urlsplit(interface.url)
        if (actual.scheme, actual.netloc) != (trusted.scheme, trusted.netloc):
            raise UnsafeAddress(f"The card points to {actual.netloc} instead.")


async def ask_agent(url: str, key: str, question: str) -> tuple[AgentCard, str]:
    """Returns the other agent's card and its answer."""
    async with httpx2.AsyncClient(timeout=SECONDS) as public:
        card = await A2ACardResolver(public, url).get_agent_card()
    check_address(url, card)

    headers = {"Authorization": f"Bearer {key}"}
    async with httpx2.AsyncClient(timeout=SECONDS, headers=headers) as private:
        client = await create_client(card, ClientConfig(streaming=False, httpx_client=private))
        message = new_text_message(question, role=Role.ROLE_USER)
        answer = ""
        async for part in client.send_message(SendMessageRequest(message=message)):
            if part.HasField("message"):
                answer += get_message_text(part.message)
    return card, answer
