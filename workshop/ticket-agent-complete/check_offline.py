"""Facilitator check: run every workshop step against a scripted model. No API key needed.

Run it with `uv run python check_offline.py`. It proves the code wiring (tools, approvals, permission
policy, skills on the sandbox, the DeepWiki MCP server, structured output) works before the session.
It does not test the real model's choices. The step 5 and 6 checks call DeepWiki over the network.
"""

import asyncio
import copy
import json

from mistralai import agents
from mistralai.agents import testing as T

import helpdesk
import step1
import step2
import step3
import step4
import step5
import main as step6

ORIGINAL_TICKETS = copy.deepcopy(helpdesk.TICKETS)


def reset() -> None:
    helpdesk.TICKETS.clear()
    helpdesk.TICKETS.update(copy.deepcopy(ORIGINAL_TICKETS))
    helpdesk.ESCALATIONS.clear()


def check(label: str, condition: bool, detail: object = "") -> None:
    print(f"{'PASS' if condition else 'FAIL'}  {label}" + (f"  ({detail})" if not condition else ""))
    if not condition:
        raise SystemExit(1)


def tool_results(events: list[object]) -> list[tuple[str, bool, str]]:
    """(tool name, is_error, text) for each tool result the model received, from on_event events."""
    results = []
    for event in events:
        entry = getattr(event, "entry", None)
        if type(event).__name__ == "EntryCompleted" and type(entry).__name__ == "ToolResultEntry":
            text = " ".join(getattr(block, "text", "") for block in entry.content)
            results.append((entry.name, bool(entry.is_error), text))
    return results


async def main() -> None:
    # Step 1: model + instructions only.
    model = T.ScriptedModel([T.reply("I triage support tickets.")])
    state = await step1.agent.override(model=model).run("What do you do?")
    check("step1: a plain turn completes", isinstance(state, agents.Completed) and state.text, state)

    # Step 2: a read tool runs and its result reaches the model.
    reset()
    model = T.ScriptedModel([T.call("get_ticket", ticket_id="T-101"), T.reply("T-101 is an outage.")])
    state = await step2.agent.override(model=model).run("Look at T-101")
    check("step2: get_ticket runs", isinstance(state, agents.Completed), state)
    check("step2: tool call recorded", [c.name for c in state.tool_calls] == ["client.get_ticket"], state.tool_calls)
    model.assert_consumed()

    # Step 2: an unknown ID raises ToolError, the turn continues.
    reset()
    model = T.ScriptedModel([T.call("get_ticket", ticket_id="T-999"), T.reply("That ticket doesn't exist.")])
    state = await step2.agent.override(model=model).run("Look at T-999")
    check("step2: ToolError doesn't fail the turn", isinstance(state, agents.Completed), state)

    # Step 3: escalate asks for approval; with nobody answering, the turn is Blocked.
    reset()
    model = T.ScriptedModel([T.call("escalate_ticket", ticket_id="T-101", team="platform", summary="Outage.")])
    state = await step3.agent.override(model=model).run("Escalate T-101")
    check("step3: escalate without an answer is Blocked", isinstance(state, agents.Blocked), state)
    check("step3: nothing escalated yet", helpdesk.ESCALATIONS == [], helpdesk.ESCALATIONS)
    print("      approval title:", [cb.title for cb in state.callbacks])
    await step3.agent.session(state.session_id).cancel()

    # Step 3: an approval handler that allows lets the call run.
    reset()
    model = T.ScriptedModel(
        [T.call("escalate_ticket", ticket_id="T-101", team="platform", summary="Outage."), T.reply("Escalated.")]
    )
    state = await step3.agent.override(model=model).run(
        "Escalate T-101", on_approval=lambda ctx, request: agents.AllowApproval()
    )
    check("step3: allowed escalation completes", isinstance(state, agents.Completed), state)
    check("step3: escalation recorded", len(helpdesk.ESCALATIONS) == 1, helpdesk.ESCALATIONS)

    # Step 3: a handler that denies keeps the call from running; the model is told.
    reset()
    model = T.ScriptedModel(
        [T.call("escalate_ticket", ticket_id="T-101", team="platform", summary="Outage."), T.reply("Not escalated.")]
    )
    state = await step3.agent.override(model=model).run(
        "Escalate T-101", on_approval=lambda ctx, request: agents.DenyApproval()
    )
    check("step3: denied escalation completes", isinstance(state, agents.Completed), state)
    check("step3: nothing escalated after deny", helpdesk.ESCALATIONS == [], helpdesk.ESCALATIONS)

    # Step 3: escalating the same ticket twice is refused, even when a person approves both calls.
    reset()
    events = []
    model = T.ScriptedModel([
        T.call("escalate_ticket", ticket_id="T-101", team="platform", summary="Outage."),
        T.call("escalate_ticket", ticket_id="T-101", team="platform", summary="Outage."),
        T.reply("Escalated once."),
    ])
    state = await step3.agent.override(model=model).run(
        "Escalate T-101", on_approval=lambda ctx, request: agents.AllowApproval(), on_event=events.append
    )
    check("step3: duplicate escalation turn completes", isinstance(state, agents.Completed), state)
    check("step3: only one escalation recorded", len(helpdesk.ESCALATIONS) == 1, helpdesk.ESCALATIONS)
    results = tool_results(events)
    check("step3: second call is refused", results[-1][1] and "already escalated" in results[-1][2], results)

    # Step 4: the skill loads from the sandbox through the built-in skill tool, and the policy allows it.
    reset()
    events: list[object] = []
    model = T.ScriptedModel([T.call("skill", name="triage-policy"), T.reply("Loaded the policy.")])
    state = await step4.agent.override(model=model).run("Triage T-103", on_event=events.append)
    check("step4: skill turn completes on BashkitSandbox", isinstance(state, agents.Completed), state)
    results = tool_results(events)
    check("step4: skill.read is called", [r[0] for r in results] == ["skill.read"], results)
    name, is_error, text = results[0]
    check("step4: skill.read isn't denied", not is_error, text)
    check("step4: the skill body reaches the model", "Ticket triage policy" in text, text[:200])

    # Step 5: a real call to the DeepWiki MCP server, allowed by the deepwiki.* rule.
    reset()
    events = []
    model = T.ScriptedModel(
        [T.call("deepwiki_read_wiki_structure", repoName="mistralai/client-python"), T.reply("Researched.")]
    )
    state = await step5.agent.override(model=model).run("Triage T-102", on_event=events.append)
    check("step5: MCP turn completes", isinstance(state, agents.Completed), state)
    results = tool_results(events)
    check("step5: deepwiki tool is called", [r[0] for r in results] == ["deepwiki.read_wiki_structure"], results)
    check("step5: deepwiki call isn't denied", "denied by permission policy" not in results[0][2], results[0][2])
    print("      deepwiki answered:", results[0][2][:120].replace("\n", " "), "...")

    # Step 6: structured output parses into the Pydantic model.
    reset()
    report = {
        "ticket_id": "T-103",
        "severity": "P2",
        "action": "escalated",
        "team": "sdk",
        "reply_or_summary": "uv sync hangs behind a corporate proxy for an enterprise customer.",
    }
    model = T.ScriptedModel([T.reply(json.dumps(report))])
    state = await step6.reporter.override(model=model).run("T-103 triage text", output_type=step6.TriageReport)
    check("step6: reporter turn completes", isinstance(state, agents.Completed), state)
    check("step6: reporter has no tools to call", state.tool_calls == (), state.tool_calls)
    check("step6: output is a TriageReport", isinstance(state.output, step6.TriageReport), type(state.output))
    check("step6: fields parsed", state.output.severity == "P2" and state.output.team == "sdk", state.output)

    print("\nAll offline checks passed.")


if __name__ == "__main__":
    asyncio.run(main())
