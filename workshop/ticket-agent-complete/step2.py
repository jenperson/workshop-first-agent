"""Step 2: give the agent tools. Python functions the model can decide to call."""

import asyncio
from typing import Annotated

from pydantic import Field

from mistralai import agents

from helpdesk import TICKETS

TicketId = Annotated[str, Field(description="The ticket ID, such as T-101.")]


@agents.tool(model_access="direct", annotations=agents.ToolAnnotations(read_only_hint=True))
def list_open_tickets() -> list[dict[str, str]]:
    """List the open support tickets, with their ID, title and customer tier."""
    return [
        {"id": ticket_id, "title": ticket["title"], "tier": ticket["tier"]}
        for ticket_id, ticket in TICKETS.items()
        if ticket["status"] == "open"
    ]


@agents.tool(model_access="direct", annotations=agents.ToolAnnotations(read_only_hint=True))
def get_ticket(ticket_id: TicketId) -> dict[str, str]:
    """Get the full details of one support ticket."""
    if ticket_id not in TICKETS:
        # An expected failure: the model reads this message and can correct itself.
        raise agents.ToolError(f"No ticket {ticket_id}. Call list_open_tickets to see valid IDs.")
    return {"id": ticket_id, **TICKETS[ticket_id]}


agent = agents.Agent(
    model="mistral-large-4",
    name="ticket-triage-agent",
    instructions=(
        "You triage developer support tickets for a team that maintains open-source libraries. "
        "Be concise and friendly. Use your tools to look tickets up; never invent ticket details."
    ),
    tools=[list_open_tickets, get_ticket],
)


async def main() -> None:
    result = await agent.run("Which open ticket looks the most urgent, and why?")
    if isinstance(result, agents.Completed):
        print(result.text)
        print("Tools called:", [call.name for call in result.tool_calls])


if __name__ == "__main__":
    asyncio.run(main())
