# Facilitator guide: Build your first Mistral agent (60 min)

## The session at a glance

| Time | Block | Attendee artifact | Fallback if behind |
|---|---|---|---|
| 0:00–0:15 | Slides (`slides/first-mistral-agent.pptx`) | — | Merge slides 7 and 8 |
| 0:15–0:20 | Set up the project | `pyproject.toml`, `.env`, `helpdesk.py` | Pair people up; share the reference folder |
| 0:20–0:24 | Create your first agent | `main.py` = `step1.py` | `cp ../ticket-agent-complete/step1.py main.py` |
| 0:24–0:31 | Give the agent tools | `main.py` = `step2.py` | `cp ../ticket-agent-complete/step2.py main.py` |
| 0:31–0:36 | Require approval | `main.py` = `step3.py` | `cp ../ticket-agent-complete/step3.py main.py` |
| 0:36–0:43 | Teach the agent a skill | `main.py` = `step4.py` + `skills/` | `cp ../ticket-agent-complete/step4.py main.py && cp -r ../ticket-agent-complete/skills .` |
| 0:43–0:51 | MCP and connectors | `main.py` = `step5.py` | Connectors stay slide-only |
| 0:51–0:55 | Structured output + run | `main.py` = `main.py` (step 6) | Skip; show it on the projector |
| 0:55–1:00 | Wrap-up and Q&A | — | — |

**Rule for the room:** everyone edits one file, `main.py`, because `agents chat` loads `agent` from `main.py`. Anyone who falls behind copies the checkpoint for the current step over their `main.py` and keeps going. Nobody debugs alone for more than 2 minutes.

## Before the session

### A week before

- [ ] Send `PREWORK.md` (and `WINDOWS.md`) to attendees. Ask Windows users to check whether their laptop is ARM64.
- [ ] Confirm attendees can create API keys in their workspace, or prepare workshop keys with a spend limit.
- [ ] Make sure attendees have the repo (it's in `PREWORK.md`). Everyone builds in `workshop/ticket-agent`, next to the reference in `workshop/ticket-agent-complete`, so catch-up paths are the same for everyone.

### The day before

- [ ] Run the offline check. It needs no API key and tests every step's wiring, including a real call to DeepWiki:

  ```bash
  cd workshop/ticket-agent-complete
  uv run python check_offline.py
  ```

  Every line should say `PASS`. Two warnings are expected: `catalogue_unavailable` (no API key) and the Bashkit "writable mount" notice.
- [ ] Do a real run of every step with your key, in order, and note what the model actually does. Update any "should" sentence in `README.md` that doesn't match:

  ```bash
  cp .env.example .env   # add your key
  for step in step1 step2 step3 step4 step5 main; do echo "== $step"; uv run --env-file .env python $step.py; done
  ```

- [ ] Check that DeepWiki is up: `curl -sI https://mcp.deepwiki.com/mcp`.
- [ ] Check for a new `mistralai-agents` release. The SDK is in public preview, and the workshop pins `1.1.0`.

### On the day

- [ ] Terminal font large, editor and terminal side by side, notifications off.
- [ ] Open `workshop/README.md` on the second screen or in a browser so you can scroll it with the room.
- [ ] Have `ticket-agent-complete/` open in a second editor window for live diffs.

## Talking points per block

### Slides (0:00–0:15)

Speaker notes are in `slides/speaker-notes.md`. The three ideas to land:

1. An agent is a **loop**: the model picks the next step, the harness runs it, and the result goes back to the model.
2. Use an agent only when you **can't write the steps in advance**. Use plain code or one model call when you can, and a workflow when you can write the rules down but need durability.
3. **Every capability is also a permission.** Tools, skills and MCP servers all go through the same permission policy. Connectors add *whose identity* the agent uses.

### Set up the project (0:15–0:20)

- Put slide 15 (workshop credits) on screen and leave it there for the whole setup block. Attendees scan the QR code or open the link, sign in and redeem the code on the slide before their first `uv run`.

- **Windows attendees:** point them to `WINDOWS.md` before you start. The three things that trip people up are:
  - No `touch`. Use `New-Item`.
  - `echo ... > .env` in PowerShell 5.1 writes UTF-16, so the key doesn't load. Create `.env` in the editor instead.
  - On ARM64 laptops, `bashkit` has no native build. Use the x64-Python command in `WINDOWS.md`.

- If someone sees `Failed to spawn: agents`, the `uv add` step failed. Read the error above it.
- If a corporate proxy returns `403 Forbidden` for a package, add an older version of that package to the `uv add` line. On the development machine, `cachetools 7.3.5` was blocked, and `uv add "mistralai-agents[bashkit]==1.1.0" "cachetools<7.3.5"` fixed it.
- `KeyError: 'Required environment variable is not set: MISTRAL_CLIENT_API_KEY'` means the key isn't loaded. Check `.env` and the `--env-file .env` flag.

### First agent (0:20–0:24)

- Show that `instructions` is the system prompt. Ask: "What would happen if we asked it about ticket T-101 right now?" (It can't see tickets, so it should say so or make something up. That motivates tools.)

### Tools (0:24–0:31)

- The docstring is the most important line of a tool. Make it obvious that the model never sees the function body.
- `result.tool_calls` names tools `client.get_ticket`, not `get_ticket`. Point this out now, because permission rules use these IDs in the next step.
- **Aside, if asked:** without `model_access="direct"`, the model calls tools from TypeScript it writes in the built-in `run_typescript` tool. That's programmatic tool calling, and it lets the model chain several calls in one step. We use direct access so the calls are easy to read.

### Approvals (0:31–0:36)

- Frame it as authorization *inside* the agent. It's the agent equivalent of least-privilege IAM.
- Run it twice live, once with `y` and once with `n`, and show that a denial doesn't crash the turn. The model reads "denied" and adapts.
- In `agents chat`, the prompt offers `[a]lways in this session`. That allows the same call *with the same arguments* for the rest of the session.

### Skills (0:36–0:43)

- The key idea is **progressive disclosure**: only the description is in the prompt until the agent decides it needs the body.
- **Do this live:** comment out the `skill.read` rule and run again. The model gets "Tool call denied by permission policy." It's the most memorable way to show that `default="deny"` covers built-in tools too.
- If someone asks why a sandbox is needed: skills are served as files, and the default `NoSandbox()` can't hold files. The SDK refuses with a message that suggests `BashkitSandbox()`.

### MCP and connectors (0:43–0:51)

- Spend about 4 minutes on DeepWiki live, then about 4 minutes on the connector read-along and the identity table (slide 12).
- The question to ask the room: "If this agent posts a comment in Linear, *whose name* is on it?" With a connector, it's the user who ran the session. With an MCP token or a secret, it's whoever owns that credential.
- `agents chat` can't answer sign-in callbacks. It refuses them automatically. That's one reason connectors need an app with `on_sign_in=`, or a connection made in Studio beforehand.
- **Optional live demo** (only if you've already connected GitHub in Studio): add `connectors=[agents.connector("github")]` and ask "What are my most recent GitHub notifications?" Don't attempt this without testing it first.

### Structured output and wrap-up (0:51–1:00)

- `output_type` on `run()`, not on the agent, so chat stays plain text.
- If there's time, show the deploy path from the projector only: `git init && git add -A && git commit -m "ticket agent" && uv run --env-file .env agents deploy`, then the trace in Studio. Deploying needs the right workspace role, so don't ask attendees to do it.
- Close on the component map slide and the "Next steps" links in the README.

## Fallbacks

| Problem | What to do |
|---|---|
| No API key for an attendee | Pair them with a neighbor, or hand out a workshop key |
| DeepWiki is down | The run doesn't fail. Show the `Notice` the session emits as a teaching moment about resilience, and move on to connectors |
| A step won't run | `cp ../ticket-agent-complete/stepN.py main.py` and continue |
| Room is behind at 0:43 | Do DeepWiki live as a demo only, then do structured output as a demo only |
| Model takes an unexpected path | Treat it as a teaching moment. Agents choose their own steps, which is why approvals exist |

## Files in this folder

- `README.md`: the attendee build-along.
- `WINDOWS.md`: the PowerShell version of every command, plus Windows on ARM and `.env` encoding fixes.
- `PREWORK.md`: email this before the session.
- `ticket-agent-complete/`: the reference solution. Attendees create their own `ticket-agent/` next to it, which is gitignored.
  - `step1.py`–`step6.py`: a checkpoint for each step. `main.py` is the same as `step6.py`.
  - `helpdesk.py`: the mock helpdesk.
  - `skills/triage-policy/SKILL.md`: the skill.
  - `check_offline.py`: the pre-session wiring check, which runs against a scripted model.
