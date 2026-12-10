# Before the workshop: Agents, Workflows, or Code? Build with Mistral

Please complete these steps before the session. They take about 10 minutes. The hands-on part of the workshop is 25 minutes, so there's no time to install tools during it: if you skip this, you'll spend the build waiting on downloads.

## 1. Install uv

uv is the Python package manager we'll use. It also installs Python for you.

- **macOS / Linux:**

  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

- **Windows (PowerShell):**

  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

Other options are in the [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/). Open a new terminal afterwards and check that `uv --version` works.

**Windows only:** check which processor you have by running `$env:PROCESSOR_ARCHITECTURE` in PowerShell. If it prints `ARM64`, read the "Windows on ARM" section of `WINDOWS.md` before step 3, because step 3's command is different for you.

## 2. Create a Mistral API key

1. Sign in to [Studio](https://console.mistral.ai).
2. Create an API key. See [API keys](https://docs.mistral.ai/admin/identity-access/api-keys) if you can't find the option, or if your workspace doesn't let you create one. If it doesn't, tell the organizer before the session.
3. Save the key somewhere safe. You'll paste it into a `.env` file during the workshop.

### Check that your key works

Send one small request with your key. Replace `YOUR_KEY` with the key you just created.

- **macOS / Linux:**

  ```bash
  curl -s https://api.mistral.ai/v1/chat/completions \
    -H "Authorization: Bearer YOUR_KEY" \
    -H "Content-Type: application/json" \
    -d '{"model": "mistral-medium-latest", "messages": [{"role": "user", "content": "Reply with the single word: ready"}]}'
  ```

- **Windows (PowerShell):**

  ```powershell
  $headers = @{ Authorization = "Bearer YOUR_KEY" }
  $body = '{"model": "mistral-medium-latest", "messages": [{"role": "user", "content": "Reply with the single word: ready"}]}'
  Invoke-RestMethod -Uri https://api.mistral.ai/v1/chat/completions -Method Post -Headers $headers -ContentType "application/json" -Body $body
  ```

If it works, the response includes `"content": "ready"` (PowerShell shows it under `choices`). If you see `{"detail":"Invalid API Key"}`, the key is wrong or wasn't copied in full: create a new one. If you get an error about billing, quota or credits, that's fine: you'll redeem workshop credits at the start of the session. For any other error, tell the organizer before the session.

## 3. Download Python and the Agents SDK ahead of time

This command downloads Python 3.12 and the Agents SDK into uv's cache, so the workshop install is fast even on conference Wi-Fi:

```bash
uvx --python 3.12 --from "mistralai-agents[bashkit]==1.2.1" agents --version
```

You should see `mistralai-agents 1.2.1`.

On Windows ARM64, use the x64 Python build instead (see `WINDOWS.md`):

```powershell
uvx --python cpython-3.12-windows-x86_64-none --from "mistralai-agents[bashkit]==1.2.1" agents --version
```

## 4. Get the workshop repo

The repo has the workshop guide and a finished reference solution you can copy from if you fall behind. Clone it:

```bash
git clone https://github.com/jenperson/workshop-first-agent.git
```

No git? On the [repo page](https://github.com/jenperson/workshop-first-agent), select **Code**, then **Download ZIP**, and unzip it.

During the workshop, you'll build your agent in the repo's `workshop` folder, next to the reference solution in `workshop/ticket-agent-complete`.

## 5. Optional: read ahead

- [What an agent is in the Agents SDK](https://docs.mistral.ai/studio/agents) (5 minutes)
- [Choose between an agent, a workflow and an app](https://docs.mistral.ai/studio/choose-what-to-build) (3 minutes)

## Troubleshooting

- **`agents: command not found` or `Failed to spawn: agents`:** the install step failed. Scroll up for the real error.
- **`403 Forbidden` from a package index:** your company's package proxy is blocking a package. Contact the organizer, or try again on a network without the proxy.
- **Windows:** the workshop guide uses macOS/Linux commands. `WINDOWS.md` has the PowerShell version of each one, including the safe way to create the `.env` file.
- **Python version errors:** the SDK supports Python 3.12, 3.13 and 3.14. Keep the `--python 3.12` flag and uv handles it.
