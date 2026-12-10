# Windows companion sheet

The workshop guide (`README.md`) shows macOS and Linux commands. If you're on Windows, use **PowerShell** and the commands on this page instead. All the Python code in the guide is the same on every platform. Only the shell commands change.

Keep this page open next to the guide. The sections follow the guide's steps in order.

## Before you start

### Check your processor

Run this in PowerShell:

```powershell
$env:PROCESSOR_ARCHITECTURE
```

- **`AMD64`** (most Windows laptops): follow this page as written.
- **`ARM64`** (Snapdragon / Copilot+ PCs and other ARM laptops): read [Windows on ARM](#windows-on-arm) first. One package the workshop needs doesn't ship a native ARM build yet.

### Install uv

If you didn't do the pre-work:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Close and reopen PowerShell, then check that `uv --version` works.

### Get the workshop repo

The clone command is the same as in the guide:

```powershell
git clone https://github.com/jenperson/workshop-first-agent.git
cd workshop-first-agent\workshop
```

No git? On the repo page, select **Code**, then **Download ZIP**, and unzip it. Then open PowerShell in its `workshop` folder.

## Set up the project

### Initialize the project

These are the same commands as in the guide. Run them from the `workshop` folder of the repo, or from any empty folder if you're not using the repo:

```powershell
uv init --bare --python 3.12 --pin-python ticket-agent
cd ticket-agent
uv add "mistralai-agents[bashkit]==1.2.1"
```

Keep the quotes around `mistralai-agents[bashkit]==1.2.1`. Without them, PowerShell can misread the square brackets.

### Add your API key

PowerShell has no `touch` command. The safest way to create `.env` is to create it in your editor, put this one line in it, and save:

```
MISTRAL_API_KEY=your-key-here
```

To do it from PowerShell instead, use exactly this command:

```powershell
Set-Content -Path .env -Value "MISTRAL_API_KEY=your-key-here" -Encoding ascii
```

> **Don't use `echo "..." > .env`.** In Windows PowerShell 5.1 (the version built into Windows), `>` writes the file as UTF-16, and uv may not read the key from it. You'd see `Required environment variable is not set` even though the file looks right.

To set the key for the current PowerShell window only, instead of using `.env`:

```powershell
$env:MISTRAL_API_KEY = "your-key-here"
```

### Confirm the install

```powershell
uv run agents --version
```

You should see `mistralai-agents 1.2.1` or later.

### Add the mock helpdesk

Create the file, then paste the `helpdesk.py` code from the guide into it:

```powershell
New-Item helpdesk.py
```

If you're working in the repo, you can copy the finished file instead:

```powershell
Copy-Item ..\ticket-agent-complete\helpdesk.py .
```

## Create your first agent

```powershell
New-Item main.py
```

Paste the code from the guide, then run it with the same command as in the guide:

```powershell
uv run --env-file .env python main.py
```

The terminal chat is also the same:

```powershell
uv run --env-file .env agents chat
```

Type the example prompts listed under "Chat with it" in the guide. To leave the chat, type `/exit`. The guide's Ctrl+D shortcut is a macOS and Linux convention, so use `/exit` on Windows.

## Give the agent tools · Require approval

These steps change only `main.py`. Run commands are identical to the guide:

```powershell
uv run --env-file .env python main.py
uv run --env-file .env agents chat
```

Type the example prompts listed under each chat step in the guide.

## Teach the agent a skill

Create the skill folder and file. `New-Item` creates any missing parent folders for you:

```powershell
New-Item -ItemType Directory -Force skills\triage-policy
New-Item skills\triage-policy\SKILL.md
```

Paste the `SKILL.md` content from the guide and save it. Run it:

```powershell
uv run --env-file .env python main.py
```

The sandbox in this step (`BashkitSandbox`) is a Bash interpreter built into the Python package. It doesn't need Git Bash, WSL or Docker on your machine.

When the run starts, you'll see `bashkit: warning: writable mount at … — scripts can modify host files`, with a path in your Windows temp folder. That's expected, as the guide explains: commands the agent runs can only write inside that temporary folder, and the SDK deletes it when the session ends.

## Connect an external service with MCP · Return structured output · Run the agent

These steps change only `main.py`. Run the same commands as above.

## Catch up if you fall behind

If the facilitator says to copy a checkpoint, run this from your `ticket-agent` folder inside the repo. Replace `step3` with the checkpoint you need. Checkpoints are numbered from "Create your first agent", so they're one behind the guide's step list:

| Checkpoint | Guide step |
|---|---|
| `step1.py` | Create your first agent |
| `step2.py` | Give the agent tools |
| `step3.py` | Require approval before the agent acts |
| `step4.py` | Teach the agent a skill |
| `step5.py` | Connect an external service with MCP |
| `step6.py` | Return structured output |


```powershell
Copy-Item ..\ticket-agent-complete\step3.py main.py -Force
```

From `step4.py` on, also copy the skill:

```powershell
Copy-Item ..\ticket-agent-complete\skills . -Recurse -Force
```

## Quick translation table

| macOS / Linux | Windows PowerShell |
|---|---|
| `touch main.py` | `New-Item main.py` |
| `mkdir -p skills/triage-policy` | `New-Item -ItemType Directory -Force skills\triage-policy` |
| `cp ../ticket-agent-complete/step3.py main.py` | `Copy-Item ..\ticket-agent-complete\step3.py main.py -Force` |
| `cp -r ../ticket-agent-complete/skills .` | `Copy-Item ..\ticket-agent-complete\skills . -Recurse -Force` |
| `export MISTRAL_API_KEY="..."` | `$env:MISTRAL_API_KEY = "..."` |
| `echo "KEY=value" > .env` | `Set-Content -Path .env -Value "KEY=value" -Encoding ascii` |
| Ctrl+D to exit the chat | `/exit` |
| `uv ...` | `uv ...` (identical) |

## Windows on ARM

The workshop's sandbox package, `bashkit`, publishes builds for Windows x64 but not for Windows ARM64. Without a fix, `uv add` tries to compile it from source and fails.

The fix is to use the x64 build of Python, which Windows on ARM runs through its built-in emulation. Create the project with this command instead of the one in "Initialize the project":

```powershell
uv init --bare --python cpython-3.12-windows-x86_64-none --pin-python ticket-agent
cd ticket-agent
uv add "mistralai-agents[bashkit]==1.2.1"
```

Everything else on this page stays the same. Emulated Python is somewhat slower, but the workshop's code spends most of its time waiting on the model, not computing.

If that doesn't work on your machine, the first agent, tools and approvals steps don't need `bashkit`. Install with `uv add "mistralai-agents==1.2.1"`, follow along through "Require approval before the agent acts", then pair with a neighbor for the remaining steps.

## Troubleshooting

- **`Required environment variable is not set: MISTRAL_CLIENT_API_KEY`:** the key isn't loaded. Check that `.env` contains the key line, that you saved it with an editor or with `Set-Content ... -Encoding ascii`, and that your command includes `--env-file .env`.
- **`running scripts is disabled on this system`** when installing uv: use the exact install command above. It includes `-ExecutionPolicy ByPass` for that one command.
- **`uv` isn't recognized** after installing: close and reopen PowerShell so it picks up the new PATH.
- **`403 Forbidden` from a package index:** your company's package proxy is blocking a package. Tell the facilitator.
