"""Step 1: the smallest useful agent. A model plus instructions."""

import asyncio

from mistralai import agents

agent = agents.Agent(
    model="mistral-large-4",
    name="ticket-triage-agent",
    instructions=(
        "You triage developer support tickets for a team that maintains open-source libraries. "
        "Be concise and friendly."
    ),
)


async def main() -> None:
    result = await agent.run("In two sentences, what do you do?")
    print(result.text)


if __name__ == "__main__":
    asyncio.run(main())
