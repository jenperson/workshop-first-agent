# Build your first Mistral agent

The [Mistral Agents SDK](https://docs.mistral.ai/studio/agents) builds agents in Python that run on your laptop, on your own servers, or as managed agents on Mistral. An agent pairs a model with a harness. The model decides the next step, either to answer or to call a tool, and the harness runs that step, records it and hands the result back. You describe what the agent is for and what it's allowed to touch. The SDK runs the loop.

In this tutorial, you'll build a ticket triage agent for a team that maintains open-source libraries. It reads support tickets from a mock helpdesk, decides how severe each one is using a written triage policy, researches the GitHub repositories that tickets mention, and escalates urgent tickets to the right team. Before it escalates anything, it asks a human for approval. It runs on [Mistral Large 4](https://mistral.ai/news/mistral-large-4/).

Each step adds one component to the same agent, so you can see what that component changes. Tools let the agent act. Approvals and a permission policy limit which of those actions run without a human. A skill gives the agent know-how it loads only when a task needs it, and the sandbox gives that skill somewhere to live. An MCP server connects the agent to an external service. The last step returns a typed result your code can use instead of free text.

The finished agent fits together like this. Every call the model makes goes through the permission policy before it reaches a tool, a skill, an MCP server or a connector:

```mermaid
flowchart LR
    app(["You or your app<br/>agent.run · agents chat"])

    subgraph agent["ticket-triage-agent"]
        direction TB
        model["Model + instructions<br/>mistral-large-4"]
        harness["Harness<br/>runs the loop"]
        policy["Permission policy<br/>allow · ask · deny"]
        model <-->|next step| harness
        harness --> policy
    end

    subgraph reach["What the agent can reach"]
        direction TB
        tools["Your tools<br/>list_open_tickets<br/>get_ticket"]
        human(["A human approves"])
        escalate["Your tool<br/>escalate_ticket"]
        sandbox["Sandbox: BashkitSandbox<br/>holds the triage-policy skill"]
        mcp["MCP server: DeepWiki<br/>no credential needed"]
        connector["Connector: Linear<br/>acts as the signed-in user"]
    end

    app -->|message| harness
    harness -->|answer or TriageReport| app
    policy -->|allow| tools
    policy -->|ask| human
    human --> escalate
    policy -->|allow skill.read| sandbox
    policy -->|"allow deepwiki.*"| mcp
    policy -.->|read-along only| connector

    classDef ink fill:#171722,stroke:#171722,color:#F5F4EF
    classDef amber fill:#FFAF01,stroke:#FFAF01,color:#171722
    classDef orange fill:#FF8204,stroke:#FF8204,color:#171722
    classDef signature fill:#FA500F,stroke:#FA500F,color:#FFFFFF
    classDef red fill:#E51300,stroke:#E51300,color:#FFFFFF
    classDef deep fill:#C4001D,stroke:#C4001D,color:#FFFFFF
    classDef later fill:#F5F4EF,stroke:#C4001D,stroke-dasharray:5 5,color:#171722
    class app,human ink
    class model amber
    class harness orange
    class policy signature
    class tools,escalate red
    class sandbox,mcp deep
    class connector later
    style agent fill:#F5F4EF,stroke:#B8B8CC,color:#171722
    style reach fill:#F5F4EF,stroke:#B8B8CC,color:#171722
```

#### What you'll build:

- A ticket triage agent built with the [Agents SDK](https://docs.mistral.ai/studio/agents) (`mistralai-agents`) and running on `mistral-large-4`.
- Three [tools](https://docs.mistral.ai/studio/agents/learn/agent/tools): two read-only lookups and one escalation that changes state.
- A [permission policy](https://docs.mistral.ai/studio/agents/learn/agent/approvals) that allows reads, asks a human before escalating and denies everything else.
- A `triage-policy` [skill](https://docs.mistral.ai/studio/agents/learn/agent/skills) that runs in an in-process [sandbox](https://docs.mistral.ai/studio/agents/learn/environment/local-sandboxes).
- A connection to the public [DeepWiki MCP server](https://docs.mistral.ai/studio/agents/learn/agent/connectors), with no account or credential required.
- A typed `TriageReport` result built with Pydantic.

#### What you'll need:

- [uv](https://docs.astral.sh/uv/getting-started/installation/), Astral's Python package manager. uv downloads Python 3.12 for you if you don't have it.
- A Mistral API key from [Studio](https://console.mistral.ai). See [API keys](https://docs.mistral.ai/admin/identity-access/api-keys) if you haven't created one before.
- A terminal and the editor of your choice.
- A copy of the [workshop repo](https://github.com/jenperson/workshop-first-agent). It's optional, but it includes the finished reference solution, so you can catch up if you fall behind:

```bash
git clone https://github.com/jenperson/workshop-first-agent.git
```

If you completed the pre-work, all of this is already installed. On Windows, use PowerShell and keep the [Windows companion sheet](WINDOWS.md) open: it has the PowerShell version of every command in this tutorial.

## Steps

1. Set up the project
2. Create your first agent
3. Give the agent tools
4. Require approval before the agent acts
5. Teach the agent a skill
6. Connect an external service with MCP
7. Return structured output
8. Run the agent

Each step has a checkpoint in the repo's `workshop/ticket-agent-complete` folder. Checkpoints start at "Create your first agent", so `step1.py` is step 2 above, `step2.py` is step 3, and so on up to `step6.py`, "Return structured output". If you fall behind, copy the checkpoint for the step you're on over your `main.py` and keep going. From `step4.py` on, also copy the skill with `cp -r ../ticket-agent-complete/skills .`. For example, from your `ticket-agent` folder:

```bash
cp ../ticket-agent-complete/step3.py main.py
```

If you hit an error, see [Troubleshooting](#troubleshooting) at the end of this guide.

## Set up the project

*About 2 minutes, with the pre-work done.*

We'll create a minimal Python project, install the Agents SDK and add the mock helpdesk the agent will work with.

#### Initialize the project

From the `workshop` folder of the repo, use the following commands to create a project pinned to Python 3.12 and install the SDK. If you're not using the repo, run them from any empty folder instead.

```bash
uv init --bare --python 3.12 --pin-python ticket-agent
cd ticket-agent
uv add "mistralai-agents[bashkit]==1.2.1"
```

- `--bare` creates only a `pyproject.toml`, and `--pin-python` writes a `.python-version` file so every `uv run` uses 3.12. The SDK supports Python 3.12 to 3.14.
- The `[bashkit]` extra installs `BashkitSandbox`, an in-process sandbox we'll use in step 5. It needs no Docker and no cloud account.
- We pin the version because the Agents SDK is in public preview.
- The repo's `.gitignore` excludes `workshop/ticket-agent`, so your code and your `.env` file stay out of the repo.

#### Add your API key

Create a `.env` file for your key:

```bash
touch .env
```

Add the following line to `.env`, replacing the placeholder with your key:

```bash
MISTRAL_API_KEY=your-key-here
```

Every `uv run --env-file .env ...` command in this tutorial loads the key from this file. Don't commit `.env` to git. If you export `MISTRAL_API_KEY` in your shell, that value takes precedence over the one in `.env`.

#### Confirm the install

Use the following command to print the SDK version:

```bash
uv run agents --version
```

You should see `mistralai-agents 1.2.1` or later.

#### Add the mock helpdesk

In production, your tickets would live in a service such as Linear, Jira or GitHub Issues. For this workshop, they live in a Python dictionary so nobody needs an account. Create the file:

```bash
touch helpdesk.py
```

This code block is lengthy, but not important to understanding agents. Add the following code to `helpdesk.py`, or, if you're working in the repo, copy the finished file instead with `cp ../ticket-agent-complete/helpdesk.py .`:

```python
"""A mock helpdesk: the stand-in for a real ticketing system.

In production, your tickets live in a service such as Linear, Jira or GitHub Issues, and the agent
reaches them through a connector (for example, ``agents.connector("linear")``) that acts as the user
running the session. For this workshop, we keep the tickets in memory so nobody needs an account.
"""

TICKETS: dict[str, dict[str, str]] = {
    "T-101": {
        "title": "Production outage: every chat completion returns HTTP 500",
        "customer": "Acme Logistics",
        "tier": "enterprise",
        "body": (
            "Since 09:00 UTC, every request from our production backend to the chat completions "
            "endpoint fails with HTTP 500. Nothing changed on our side. Our order routing is down."
        ),
        "status": "open",
    },
    "T-102": {
        "title": "How do I stream responses with the Python client?",
        "customer": "Solo developer",
        "tier": "free",
        "body": (
            "I'm using the mistralai/client-python library. The docs mention streaming but I can't "
            "find which method to call. Is there an example?"
        ),
        "status": "open",
    },
    "T-103": {
        "title": "uv sync hangs behind our corporate proxy",
        "customer": "Globex Bank",
        "tier": "enterprise",
        "body": (
            "Our CI runs `uv sync` for a project that uses your SDK. Behind our proxy it hangs "
            "forever. We use astral-sh/uv 0.13. Is there a setting for proxies or custom CA certs?"
        ),
        "status": "open",
    },
    "T-104": {
        "title": "Typo in the README quickstart",
        "customer": "Solo developer",
        "tier": "free",
        "body": "The README says `pip intsall mistralai`. Should be `install`.",
        "status": "open",
    },
}

# Every escalation the agent makes is recorded here, so you can check what it did.
ESCALATIONS: list[dict[str, str]] = []
```

The four tickets cover the range a triage agent sees: an outage, two how-to questions that mention real GitHub repositories, and a typo. `ESCALATIONS` records what the agent escalates, so you can check its work.

## Create your first agent

*About 3 minutes.*

The smallest useful agent is a model plus instructions. It can't do anything yet, but it already runs in the same harness the finished agent will use.

#### Define the agent

Create `main.py`. You'll edit this one file for the rest of the tutorial.

```bash
touch main.py
```

Add the following code to `main.py`:

```python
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
```

In the Agents SDK, an agent is an `agents.Agent` object. We pass it three parameters:

- `model`: the model that decides each step. It's the only required parameter.
- `name`: the name `agents serve` and `agents deploy` register the agent under. Names are unique per workspace.
- `instructions`: what the agent is for and how it should work. This is the system prompt.

`agent.run()` starts a session, sends one message and returns when the turn ends. To see every parameter, view [Configure the agent](https://docs.mistral.ai/studio/agents/learn/agent/configuring-the-agent).

#### Run it

Use the following command to run the script:

```bash
uv run --env-file .env python main.py
```

The agent describes itself in two sentences, using the role from its instructions.

#### Chat with it

The SDK also ships a terminal chat that loads the `agent` object from `main.py`:

```bash
uv run --env-file .env agents chat
```

Try one of these prompts:

- `What kinds of tickets can you help with?`
- `How would you decide whether a ticket is urgent?`
- `What's the status of ticket T-101?` The agent has no tools yet, so watch whether it says it can't see tickets or makes something up. Tools fix this in the next step.

The chat streams replies, shows each tool call as it runs and keeps the conversation history. Type `/exit` or press Ctrl+D to quit. We'll use the chat again once the agent has tools.

**Checkpoint:** your `main.py` should now match [`step1.py`](ticket-agent-complete/step1.py), apart from comments. If it doesn't run, compare the two, or copy the checkpoint over your file.

## Give the agent tools

*About 5 minutes.*

So far the model can only talk. Tools are what make it an agent. A tool is a Python function the model can decide to call, and the harness runs it and sends the result back to the model.

#### Write the read-only tools

Replace the contents of `main.py` with the following code:

```python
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
```

In the Agents SDK, a tool is a Python function, sync or async, designated with the `@agents.tool` decorator. The model never sees your code. It sees a schema built from three things you already write:

- The **function name** becomes the tool name.
- The **docstring** becomes the description. This is how the model decides *when* to call the tool, so write it for the model.
- The **type hints** become the input and output schemas. `Annotated[..., Field(description=...)]` describes an argument.

We pass two options to the decorator:

- `annotations=agents.ToolAnnotations(read_only_hint=True)`: marks the tool as read-only. Approval handlers can read this hint, which we'll use in the next step.
- `model_access="direct"`: puts the tool directly in the model's tool list. By default, the model calls your tools from short programs it writes in a built-in `run_typescript` tool, which lets it chain several calls in one step. Direct access makes each call visible as itself, which is easier to follow while you learn.

`agents.ToolError` reports an expected failure. The model reads the message and can try again, and the turn keeps going. To see the other options, view the [tools documentation](https://docs.mistral.ai/studio/agents/learn/agent/tools).

#### Run it

Use the following command to run the script:

```bash
uv run --env-file .env python main.py
```

The agent calls `list_open_tickets`, then `get_ticket` for the tickets it wants to read, and picks T-101, the production outage. The last line lists the tool calls as `client.list_open_tickets` and `client.get_ticket`. Your tools live in the `client` namespace, and these stable IDs are what permission rules match in the next step.

**Checkpoint:** your `main.py` should now match [`step2.py`](ticket-agent-complete/step2.py), apart from comments. If it doesn't run, compare the two, or copy the checkpoint over your file.

## Require approval before the agent acts

*About 4 minutes.*

Read-only tools are safe to run on their own. A tool that changes something, such as paging another team, should often wait for a person. This is authorization *inside* the agent: deciding which of its actions run, which ask first and which never run.

#### Add the escalation tool and a permission policy

Update `main.py` to match the following code. It adds `escalate_ticket`, a permission policy and an approval handler:

```python
import asyncio
from typing import Annotated, Literal

from pydantic import Field

from mistralai import agents

from helpdesk import ESCALATIONS, TICKETS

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
    ],
)

agent = agents.Agent(
    model="mistral-large-4",
    name="ticket-triage-agent",
    instructions=(
        "You triage developer support tickets for a team that maintains open-source libraries. "
        "Be concise and friendly. Use your tools to look tickets up; never invent ticket details. "
        "Escalate a ticket only when another team must act on it, and say why. "
        "If a person denies an escalation, don't ask again: explain what you'd escalate and why."
    ),
    tools=[list_open_tickets, get_ticket, escalate_ticket],
    permission_policy=policy,
)


async def ask_a_human(ctx: agents.ApprovalCallbackContext, request: agents.ApprovalRequest):
    """Answer an approval from the terminal. In a real app, this would be a button in your UI."""
    print(f"\nThe agent wants to call {request.tool.id} with {request.input}")
    answer = await asyncio.to_thread(input, "Allow it? [y/N] ")
    return agents.AllowApproval() if answer.strip().lower() == "y" else agents.DenyApproval()


async def main() -> None:
    result = await agent.run("Triage ticket T-101.", on_approval=ask_a_human)
    print(type(result).__name__)
    print(result.text)
    print("Escalations so far:", ESCALATIONS)


if __name__ == "__main__":
    asyncio.run(main())
```

These updates make the following changes:

- `escalate_ticket` changes state, so it has no `read_only_hint`. The `Literal` type limits `team` to three valid values, and the model sees them in the schema.
- `escalate_ticket` also refuses a ticket that's already escalated. A model can propose the same call twice, for example when a model call is retried, so a tool with side effects should be safe to call again. The [tools documentation](https://docs.mistral.ai/studio/agents/learn/agent/tools) recommends making side-effecting tools idempotent.
- `agents.PermissionPolicy` gives every tool call one of three [decisions](https://docs.mistral.ai/studio/agents/learn/agent/approvals). `allow` runs the call. `ask` waits for an approval. `deny` refuses the call, and the model is told why. The first matching rule wins, and `default` covers everything else. Starting from `default="deny"` is least privilege: the agent can only do what you list.
- The new last sentence of the instructions tells the agent what to do when a person says no. Without it, the model tends to ask for the same escalation again, because it still thinks the ticket needs it.
- `ask_a_human` is an approval handler. It receives the tool and its input and returns `AllowApproval()` or `DenyApproval()`. It runs `input()` in a thread because a handler shouldn't block the event loop.

If nothing answers an `ask`, `agent.run()` returns `agents.Blocked` and the call waits, by default for up to an hour. Your app can answer it later by ID, even from another process.

#### Approve or deny an escalation

Run the script and answer the prompt:

```bash
uv run --env-file .env python main.py
```

The agent reads T-101 and asks to escalate it to `platform`. Answer `y`, and the escalation appears in `ESCALATIONS`. Run it again and answer `n`. The call doesn't run, and the model reads that it was denied and explains which team should take the ticket instead.

The terminal chat handles approvals too. Open it:

```bash
uv run --env-file .env agents chat
```

Then try one of these prompts:

- `Triage every open ticket.` Approve some escalations and deny others.
- `Escalate T-104 to the docs team.` Answer `n`, and see how the agent explains the denial.
- `Escalate T-101 to the platform team.` Answer `y`, then ask the same thing again. The second call returns "already escalated" instead of paging the team twice.

`agents chat` prompts `[y]es once / [a]lways in this session / [n]o` for each escalation.

**Checkpoint:** your `main.py` should now match [`step3.py`](ticket-agent-complete/step3.py), apart from comments. If it doesn't run, compare the two, or copy the checkpoint over your file.

## Teach the agent a skill

*About 5 minutes.*

The agent's severity calls are guesses right now. Your team has rules for this, and they're too long to put in `instructions` for every turn. A [skill](https://docs.mistral.ai/studio/agents/learn/agent/skills) is a set of instructions the agent loads only when a task needs them.

The system prompt holds only each skill's name and description. When the agent decides a skill applies, it reads the full body with the built-in `skill.read` tool. This is called progressive disclosure: you can give an agent many skills without paying for all of them on every turn.

#### Write the skill

Create the skill directory and file:

```bash
mkdir -p skills/triage-policy
touch skills/triage-policy/SKILL.md
```

Add the following content to `skills/triage-policy/SKILL.md`:

```markdown
---
name: triage-policy
description: The team's rules for ticket severity and routing. Use whenever you triage, prioritize or escalate a support ticket.
---

# Ticket triage policy

## 1. Set the severity

| Severity | Meaning | Examples |
|---|---|---|
| P1 | Production is down or data is at risk | API returns errors for every request, security issue |
| P2 | A core feature is broken and there is no workaround | SDK crashes on install, auth fails for one region |
| P3 | Something is broken but there is a workaround, or it's a how-to question | Proxy setup, "how do I stream?" |
| P4 | Cosmetic | Typos, broken links in docs |

If the customer's tier is `enterprise`, raise the severity by one level (P3 becomes P2). P1 stays P1.

## 2. Decide what to do

- **P1 or P2:** escalate with `escalate_ticket`. Pick the owning team:
  - `platform`: the API itself (errors, latency, outages, auth)
  - `sdk`: a client library (`mistralai/client-python` and similar)
  - `docs`: documentation and READMEs
- **P3 or P4:** don't escalate. Draft a short reply to the customer instead. If the ticket names a
  GitHub repository, research it first so the reply is accurate.

## 3. Report back

Always end with one line in this format:

`<ticket id> · <severity> · <escalated to team | replied>`
```

The frontmatter is the part the model always sees. The `description` should say what the skill is *and when to use it*, because that's the only thing the model has to decide whether to load it. The body is plain markdown, written for the model.

#### Attach the skill and a sandbox

Make three changes to `main.py`. First, add `Path` to the imports and define where the skills live, after `from typing import ...`:

```python
from pathlib import Path
```

```python
SKILLS = Path(__file__).with_name("skills")  # resolve against this file, not the working directory
```

Next, add a rule for `skill.read` to the permission policy:

```python
policy = agents.PermissionPolicy(
    default="deny",
    rules=[
        agents.PermissionRule(tools=["client.list_open_tickets", "client.get_ticket"], decision="allow"),
        agents.PermissionRule(tools=["client.escalate_ticket"], decision="ask"),
        # New capability, new rule: with default="deny", the built-in skill.read tool is refused too.
        agents.PermissionRule(tools=["skill.read"], decision="allow"),
    ],
)
```

Next, add `environment` and `skills` to the agent:

```python
agent = agents.Agent(
    model="mistral-large-4",
    name="ticket-triage-agent",
    instructions=(
        "You triage developer support tickets for a team that maintains open-source libraries. "
        "Be concise and friendly. Use your tools to look tickets up; never invent ticket details. "
        "Escalate a ticket only when another team must act on it, and say why. "
        "If a person denies an escalation, don't ask again: explain what you'd escalate and why."
    ),
    tools=[list_open_tickets, get_ticket, escalate_ticket],
    permission_policy=policy,
    # Skills are served as files, so the agent needs an environment that can hold files.
    # BashkitSandbox runs in-process: no Docker, no cloud account.
    environment=agents.BashkitSandbox(),
    skills=[agents.LocalSkillBundle.from_directory(SKILLS / "triage-policy")],
)
```

Finally, replace `main()` so it triages T-103 and shows which tools the agent called:

```python
async def main() -> None:
    result = await agent.run("Triage ticket T-103.", on_approval=ask_a_human)
    print(type(result).__name__)
    print(result.text)
    if isinstance(result, agents.Completed):
        print("Tools called:", [call.name for call in result.tool_calls])
    print("Escalations so far:", ESCALATIONS)
```

These updates make the following changes:

- `environment` gives the agent a [sandbox](https://docs.mistral.ai/studio/agents/learn/environment/local-sandboxes), a place to run shell commands and keep files. An agent has none by default, and skills are served as files, so the SDK refuses skills without one. `BashkitSandbox` is an in-process Bash interpreter. For Python, git or full isolation, use `LocalDockerSandbox` or `MistralSandbox`.
- `skills` takes a list of skill bundles. `LocalSkillBundle.from_directory` copies the folder into the sandbox. Skills stored in Studio can go in the same list as `agents.RegistrySkill`.
- `result.tool_calls` lists every tool call in the turn, including built-in ones such as `skill.read`. Calls your policy allows run without a prompt, so this line is how you see them.
- The new permission rule matters. With `default="deny"`, the built-in `skill.read` tool is denied like any other tool, and the agent would never see the policy. **Every capability you add needs a rule.**

#### Run it

Run the script against T-103:

```bash
uv run --env-file .env python main.py
```

When the run starts, you'll see `bashkit: warning: writable mount at … — scripts can modify host files`. That's expected. The sandbox mounts a temporary folder as its workspace, commands the agent runs can only write inside it, and the SDK deletes it when the session ends.

The tool calls now include `skill.read`. T-103 has a workaround (P3), but the customer is on the `enterprise` tier, so the policy raises it to P2 and the agent asks to escalate it, usually to `sdk`. The reply includes the one-line summary format from the skill, such as `T-103 · P2 · escalated to sdk`. Try removing the `skill.read` rule and running it again: the call is denied, so the agent can't read its policy and has to guess.

**Checkpoint:** your `main.py` should now match [`step4.py`](ticket-agent-complete/step4.py), apart from comments, and `skills/triage-policy/SKILL.md` should match [the reference skill](ticket-agent-complete/skills/triage-policy/SKILL.md). If it doesn't run, compare the two, or copy the checkpoint over your file.

## Connect an external service with MCP

*About 3 minutes.*

So far everything the agent touches lives in your code. Real agents also reach external services. The Agents SDK offers two ways in, and the difference between them is **whose identity the agent uses**.

#### Add the DeepWiki MCP server

[DeepWiki](https://deepwiki.com) runs a public MCP server that answers questions about GitHub repositories. It needs no account or credential, which makes it a good first server. Make three changes to `main.py`.

Add a rule for the server's tools to the permission policy:

```python
        agents.PermissionRule(tools=["deepwiki.*"], decision="allow"),
```

Update the instructions so the agent knows when to use the server:

```python
    instructions=(
        "You triage developer support tickets for a team that maintains open-source libraries. "
        "Be concise and friendly. Use your tools to look tickets up; never invent ticket details. "
        "Escalate a ticket only when another team must act on it, and say why. "
        "If a person denies an escalation, don't ask again: explain what you'd escalate and why. "
        "When a ticket names a GitHub repository, research it with deepwiki before you answer."
    ),
```

Add `mcps` to the agent, after `skills`:

```python
    # A remote MCP server: the agent discovers its tools when the session starts.
    # DeepWiki is public, so there's no credential. For a server that needs one, add
    # auth_header_env_vars={"Authorization": "MY_TOKEN_ENV_VAR"}: the secret stays out of your code.
    mcps={"deepwiki": agents.RemoteMCP(url="https://mcp.deepwiki.com/mcp", model_access="direct")},
```

Then change the prompt in `main()` to `"Triage ticket T-102."` and run it:

```bash
uv run --env-file .env python main.py
```

These updates make the following changes:

- `agents.RemoteMCP` connects to an MCP server by URL. When the session starts, the harness lists the server's tools (`ask_wiki_question`, `read_wiki_structure` and `read_wiki_contents`) and offers them to the model.
- The dictionary key, `deepwiki`, becomes the namespace. The tools' IDs are `deepwiki.ask_wiki_question` and so on, which is why one `deepwiki.*` rule covers all of them.
- If a server is down or rejects a credential, the run doesn't fail. The session drops that server for the turn and emits an `agents.Notice` explaining why.

T-102 asks how to stream with `mistralai/client-python`. The tool calls show the agent researching the repository with a `deepwiki.*` tool, then drafting a reply instead of escalating, because the skill says a P3 ticket from a free-tier customer gets a reply.

**Checkpoint:** your `main.py` should now match [`step5.py`](ticket-agent-complete/step5.py), apart from comments. If it doesn't run, compare the two, or copy the checkpoint over your file.

#### Understand connectors

This section is a read-along. Connectors need an account in the connected service and a one-time sign-in, so we won't run one today.

A [connector](https://docs.mistral.ai/studio/agents/learn/agent/connectors) is a service from Mistral's connector catalog, such as GitHub, Linear or Notion. The important difference from an MCP server is identity. **A connector acts as the user who runs the session**, with that user's permissions in the service. If Alice runs the agent, it sees Alice's Linear issues and nothing else.

To use the real helpdesk instead of `helpdesk.py`, you'd enable the Linear connector in Studio and add one line to the agent:

```python
    connectors=[agents.connector("linear")],
```

The first time a user runs the agent without having connected Linear, the turn pauses on a sign-in instead of failing. Your app answers it with an `on_sign_in` handler:

```python
async def connect_first(sign_in: agents.OpenSignIn) -> agents.SignInAnswer:
    names = ", ".join(request.name for request in sign_in.requests)
    await asyncio.to_thread(input, f"Connect {names} in Studio, then press Enter. ")
    return agents.SignInAnswer(connected=[request.id for request in sign_in.requests])


result = await agent.run("Triage my open issues.", on_sign_in=connect_first)
```

The user's token never reaches your code. It stays in Mistral's Connectors Gateway, so you never store it or declare it as a secret.

Here are the three ways an agent can authenticate to a service, side by side:

| Integration | Whose identity? | Where the credential lives | Use it for |
|---|---|---|---|
| Your tool + [`secrets=`](https://docs.mistral.ai/studio/agents/learn/agent/secrets) | The agent's own service account | Studio's Secrets Manager, read by your tool as an environment variable | Internal APIs you own |
| `RemoteMCP` + `auth_header_env_vars` | A static credential you hold, shared by every user | An environment variable or workspace secret | Services that aren't in the catalog |
| `agents.connector(...)` | The end user running the session | The Connectors Gateway, after the user signs in | Acting on a user's behalf, with their permissions |

Authentication decides *who* the agent is when it calls a service. Authorization happens in two places: the service checks that identity's permissions, and your permission policy decides which calls run, which ask and which never run.

## Return structured output

*About 2 minutes.*

Text is good for people. Code that runs after the agent, such as a dashboard or a ticket update, needs fields it can read. We'll turn the agent's answer into a Pydantic object with one more model call: a small agent with no tools whose only job is formatting.

#### Define the report

Add `BaseModel` to the Pydantic import:

```python
from pydantic import BaseModel, Field
```

After the agent definition in `main.py`, add the following code:

```python
class TriageReport(BaseModel):
    ticket_id: str
    severity: Literal["P1", "P2", "P3", "P4"]
    action: Literal["escalated", "replied"]
    team: Literal["platform", "sdk", "docs"] | None = Field(description="Set when the ticket was escalated.")
    reply_or_summary: str = Field(description="The reply to the customer, or the summary sent to the team.")
```

Below `TriageReport`, add a second agent that only formats:

```python
# A second agent with no tools, used only to turn the triage into a typed report. Keeping structured
# output on a tool-less call means a slow or retried formatting step can never trigger a side effect.
reporter = agents.Agent(
    model="mistral-large-4",
    name="triage-reporter",
    instructions="Turn a ticket triage into a structured report. Use only the facts you're given.",
)
```

Then replace `main()` with the following code:

```python
async def main() -> None:
    result = await agent.run("Triage ticket T-103.", on_approval=ask_a_human)
    if not isinstance(result, agents.Completed):
        print(type(result).__name__, result)
        return
    print("Tools called:", [call.name for call in result.tool_calls])
    report = await reporter.run(result.text, output_type=TriageReport)
    print(report.output.model_dump_json(indent=2))
    print("Escalations so far:", ESCALATIONS)
```

These updates make the following changes:

- The triage agent runs as before and answers in text. `reporter` then makes one model call with `output_type=TriageReport`, which asks for JSON that matches the model. The `Literal` fields limit `severity`, `action` and `team` to values your code already handles.
- `report.output` is a `TriageReport` instance, not a string, so the next step in your code can read `report.output.severity` directly.
- Why not pass `output_type` to the triage agent? It applies to every model call in the turn, including the ones where the model should be calling tools. In testing on an earlier SDK version, that sometimes stalled after the escalation, and the retried call proposed the same escalation again. Keeping the typed step on an agent with no tools means a retry can never trigger a side effect.

**Checkpoint:** your `main.py` should now match [`step6.py`](ticket-agent-complete/step6.py), apart from comments. If it doesn't run, compare the two, or copy the checkpoint over your file.

## Run the agent

*Optional: try it after the session.*

Let's run the finished agent both ways and check each component:

1. Run a single triage from Python.
2. Chat with the agent in the terminal.

#### Run a single triage

Use the following command to triage T-103:

```bash
uv run --env-file .env python main.py
```

Approve the escalation when asked. The tool calls print first, typically `skill.read`, `client.get_ticket`, one or two `deepwiki.ask_wiki_question` calls and `client.escalate_ticket`, followed by the `TriageReport` in JSON. Allowed calls such as DeepWiki run without a prompt, so this list is where you see them. To watch each call live instead, use the chat below.

#### Chat with the agent

Use the following command to open the terminal chat:

```bash
uv run --env-file .env agents chat
```

Try these prompts, one at a time:

- `List the open tickets and triage each one.`
- `Why did you give T-104 that severity?`
- `What does the astral-sh/uv repo say about running behind a proxy?` Watch the `deepwiki` calls appear as they run.
- `Escalate T-104 to the platform team.` Watch the approval prompt, then answer `n`.

The chat keeps the session history, so follow-up questions work. Each turn is one run of the agent loop: the model calls tools until it has an answer, and the harness runs each call through your permission policy.

## Troubleshooting

If you're on Windows, the [Windows companion sheet](WINDOWS.md) covers PowerShell-specific problems, such as a `.env` file that doesn't load.

#### Setup

- **`KeyError: 'Required environment variable is not set: MISTRAL_CLIENT_API_KEY'`:** your key isn't loaded. Check that `.env` contains `MISTRAL_API_KEY=...` and that your command includes `--env-file .env`. A key exported in your shell takes precedence over the one in `.env`.
- **`Failed to spawn: agents` or `agents: command not found`:** the `uv add` step failed. Run it again and read the first error it prints.
- **`403 Forbidden` from a package index:** your company's package proxy is blocking a package. Tell the facilitator. Adding an older version of the blocked package to the `uv add` line usually works around it.
- **`ModuleNotFoundError: No module named 'helpdesk'`:** run the commands from your `ticket-agent` folder, next to `helpdesk.py`.
- **`cp: ../ticket-agent-complete/...: No such file or directory`:** your project isn't in the repo's `workshop` folder, so the catch-up path doesn't resolve. Use the full path to `workshop/ticket-agent-complete` instead.

#### While the agent runs

- **The run seems stuck:** a triage usually takes from 10 seconds to just over a minute, because the model reads tickets, the skill and sometimes DeepWiki before it answers. To watch progress, use `agents chat`, which shows each tool call as it runs. If nothing happens for two minutes, press Ctrl+C and run it again.
- **`bashkit: warning: writable mount at … — scripts can modify host files`:** expected from the skill step on. See [Teach the agent a skill](#teach-the-agent-a-skill).
- **A long `agents_sdk_local_runtime_closed_open_sessions` warning after Ctrl+C:** harmless. The SDK is telling you it closed the session you interrupted.
- **`tool arguments do not satisfy the declared input schema` in a tool result:** the model left out or misspelled an argument. It reads the error and usually retries with the right arguments, so you don't need to do anything.
- **`Tool call denied by permission policy.`:** a tool isn't allowed by your policy. With `default="deny"`, every tool needs a rule, including `skill.read` and `deepwiki.*`.
- **An error saying skills `cannot hold files`:** the agent has skills but no sandbox. Add `environment=agents.BashkitSandbox()` to the agent.
- **DeepWiki isn't called, or the session reports it as unreachable:** if the server is down, the run continues without it for that turn. Try again later, and remember that DeepWiki calls run without an approval prompt, so check the "Tools called" line or use `agents chat` to see them.
- **The agent proposes the same escalation twice:** answer `n`. With the "already escalated" check in `escalate_ticket`, a repeated escalation is refused even if you answer `y`.

## Success! You built a Mistral agent

You just built a ticket triage agent that:

- Uses Mistral Large 4 and follows written instructions.
- Calls Python tools whose names, docstrings and type hints define what the model sees.
- Runs read-only tools freely, asks a human before it escalates and denies everything else.
- Loads a triage policy as a skill only when a ticket needs it, from an in-process sandbox.
- Researches GitHub repositories through a remote MCP server.
- Returns a typed `TriageReport` your code can use.

You also learned how connectors act as the signed-in user, and how that differs from a service-account tool or a shared MCP credential.

You now have the foundation you need to build agents that act safely on real systems. You can view the [complete reference solution](ticket-agent-complete/), with a checkpoint file for every step.

#### Next steps

- Deploy the same project to Mistral with `agents deploy` by following [Deploy it](https://docs.mistral.ai/studio/agents/getting-started/deploy-it).
- Block forbidden calls automatically, without asking a person, with [guardrails](https://docs.mistral.ai/studio/agents/learn/agent/guardrails).
- Hand work to other agents with [subagents](https://docs.mistral.ai/studio/agents/learn/multiagent).
- Decide whether your next project should be an agent, a workflow or an app with [Choose what to build](https://docs.mistral.ai/studio/choose-what-to-build).
- Browse complete agents in the [examples gallery](https://docs.mistral.ai/studio/agents/examples).
