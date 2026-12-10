"""Step 6 (same as main.py): the finished ticket triage agent.

Every component from the workshop in one file:
  model + instructions → tools → approvals → skill + sandbox → MCP server → structured output.

Run one triage from Python:   uv run --env-file .env python main.py
Chat with it in the terminal: uv run --env-file .env agents chat
"""

import asyncio
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from mistralai import agents

from helpdesk import ESCALATIONS, TICKETS

SKILLS = Path(__file__).with_name("skills")  # resolve against this file, not the working directory

TicketId = Annotated[str, Field(description="The ticket ID, such as T-101.")]


# --- Tools: your Python functions. Name, docstring and type hints become the schema the model sees. ---
# In production these would come from a connector to your real helpdesk (see the read-along below).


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
        raise agents.ToolError(f"No ticket {ticket_id}. Call list_open_tickets to see valid IDs.")
    return {"id": ticket_id, **TICKETS[ticket_id]}


@agents.tool(model_access="direct")
def escalate_ticket(
    ticket_id: TicketId,
    team: Annotated[Literal["platform", "sdk", "docs"], Field(description="The team that should own it.")],
    summary: Annotated[str, Field(description="One sentence that tells the team what is wrong.")],
) -> str:
    """Escalate a ticket to another team. This pages that team, so use it only when the ticket needs them."""
    if ticket_id not in TICKETS:
        raise agents.ToolError(f"No ticket {ticket_id}. Call list_open_tickets to see valid IDs.")
    if TICKETS[ticket_id]["status"] == "escalated":
        # Side effects should be safe to repeat: a model can propose the same call twice.
        raise agents.ToolError(f"{ticket_id} is already escalated. Don't escalate it again.")
    ESCALATIONS.append({"ticket_id": ticket_id, "team": team, "summary": summary})
    TICKETS[ticket_id]["status"] = "escalated"
    return f"Escalated {ticket_id} to the {team} team."


# --- Authorization inside the agent: least privilege. Every capability you add needs a rule. ---

policy = agents.PermissionPolicy(
    default="deny",
    rules=[
        agents.PermissionRule(tools=["client.list_open_tickets", "client.get_ticket"], decision="allow"),
        agents.PermissionRule(tools=["client.escalate_ticket"], decision="ask"),
        agents.PermissionRule(tools=["skill.read"], decision="allow"),
        agents.PermissionRule(tools=["deepwiki.*"], decision="allow"),
    ],
)


# --- The agent ---

agent = agents.Agent(
    model="mistral-large-4",
    name="ticket-triage-agent",
    instructions=(
        "You triage developer support tickets for a team that maintains open-source libraries. "
        "Be concise and friendly. Use your tools to look tickets up; never invent ticket details. "
        "Escalate a ticket only when another team must act on it, and say why. "
        "If a person denies an escalation, don't ask again: explain what you'd escalate and why. "
        "When a ticket names a GitHub repository, research it with deepwiki before you answer."
    ),
    tools=[list_open_tickets, get_ticket, escalate_ticket],
    permission_policy=policy,
    environment=agents.BashkitSandbox(),
    skills=[agents.LocalSkillBundle.from_directory(SKILLS / "triage-policy")],
    mcps={"deepwiki": agents.RemoteMCP(url="https://mcp.deepwiki.com/mcp", model_access="direct")},
    # --- Read-along: a real connector instead of the mock helpdesk (not run in the workshop) ---
    # A connector comes from Mistral's catalog and acts as the user who runs the session, with that
    # user's permissions in the service. Enable it in Mistral Studio, connect your account, then:
    #
    # connectors=[agents.connector("linear")],
    #
    # If the user hasn't connected it yet, the turn pauses on a sign-in. Answer it with
    # agent.run(..., on_sign_in=...) in your app, or connect it in Studio and run again.
)


# --- Structured output: a typed result your code can use, instead of free text. ---


class TriageReport(BaseModel):
    ticket_id: str
    severity: Literal["P1", "P2", "P3", "P4"]
    action: Literal["escalated", "replied"]
    team: Literal["platform", "sdk", "docs"] | None = Field(description="Set when the ticket was escalated.")
    reply_or_summary: str = Field(description="The reply to the customer, or the summary sent to the team.")


# A second agent with no tools, used only to turn the triage into a typed report. Keeping structured
# output on a tool-less call means a slow or retried formatting step can never trigger a side effect.
reporter = agents.Agent(
    model="mistral-large-4",
    name="triage-reporter",
    instructions="Turn a ticket triage into a structured report. Use only the facts you're given.",
)


async def ask_a_human(ctx: agents.ApprovalCallbackContext, request: agents.ApprovalRequest):
    """Answer an approval from the terminal. In a real app, this would be a button in your UI."""
    print(f"\nThe agent wants to call {request.tool.id} with {request.input}")
    answer = await asyncio.to_thread(input, "Allow it? [y/N] ")
    return agents.AllowApproval() if answer.strip().lower() == "y" else agents.DenyApproval()


async def main() -> None:
    result = await agent.run("Triage ticket T-103.", on_approval=ask_a_human)
    if not isinstance(result, agents.Completed):
        print(type(result).__name__, result)
        return
    print("Tools called:", [call.name for call in result.tool_calls])
    report = await reporter.run(result.text, output_type=TriageReport)
    print(report.output.model_dump_json(indent=2))
    print("Escalations so far:", ESCALATIONS)


if __name__ == "__main__":
    asyncio.run(main())
