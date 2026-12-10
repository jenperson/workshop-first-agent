"""Step 5: an external service over MCP. DeepWiki answers questions about public GitHub repos, no auth needed."""

import asyncio
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from mistralai import agents

from helpdesk import ESCALATIONS, TICKETS

SKILLS = Path(__file__).with_name("skills")  # resolve against this file, not the working directory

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


# Authorization inside the agent: reading is allowed, escalating asks a human, anything else is denied.
# Rules match the tool's stable ID, "<namespace>.<name>". Your own tools live in the "client" namespace.
policy = agents.PermissionPolicy(
    default="deny",
    rules=[
        agents.PermissionRule(tools=["client.list_open_tickets", "client.get_ticket"], decision="allow"),
        agents.PermissionRule(tools=["client.escalate_ticket"], decision="ask"),
        # New capability, new rule: with default="deny", the built-in skill.read tool is refused too.
        agents.PermissionRule(tools=["skill.read"], decision="allow"),
        # The MCP server's tools get the namespace of their key in mcps=, so one glob covers them all.
        agents.PermissionRule(tools=["deepwiki.*"], decision="allow"),
    ],
)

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
    # Skills are served as files, so the agent needs an environment that can hold files.
    # BashkitSandbox runs in-process: no Docker, no cloud account.
    environment=agents.BashkitSandbox(),
    skills=[agents.LocalSkillBundle.from_directory(SKILLS / "triage-policy")],
    # A remote MCP server: the agent discovers its tools when the session starts.
    # DeepWiki is public, so there's no credential. For a server that needs one, add
    # auth_header_env_vars={"Authorization": "MY_TOKEN_ENV_VAR"}: the secret stays out of your code.
    mcps={"deepwiki": agents.RemoteMCP(url="https://mcp.deepwiki.com/mcp", model_access="direct")},
)


async def ask_a_human(ctx: agents.ApprovalCallbackContext, request: agents.ApprovalRequest):
    """Answer an approval from the terminal. In a real app, this would be a button in your UI."""
    print(f"\nThe agent wants to call {request.tool.id} with {request.input}")
    answer = await asyncio.to_thread(input, "Allow it? [y/N] ")
    return agents.AllowApproval() if answer.strip().lower() == "y" else agents.DenyApproval()


async def main() -> None:
    result = await agent.run("Triage ticket T-102.", on_approval=ask_a_human)
    print(type(result).__name__)
    print(result.text)
    if isinstance(result, agents.Completed):
        print("Tools called:", [call.name for call in result.tool_calls])
    print("Escalations so far:", ESCALATIONS)


if __name__ == "__main__":
    asyncio.run(main())
