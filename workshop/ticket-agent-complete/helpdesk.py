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
