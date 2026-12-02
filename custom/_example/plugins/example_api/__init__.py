"""Example Hermes plugin: one tool that reads JSON from your API.

Copy custom/_example/ to custom/<agent-id>/, rename the plugin, add its name under that agent's
`plugins:` in team.yaml, set EXAMPLE_API_BASE in the profile's .env, then re-run ./setup.sh --only install.
"""
import json
import os
import urllib.parse
import urllib.request


def example_api_get(args: dict, **_kw) -> str:
    base = os.environ.get("EXAMPLE_API_BASE", "").rstrip("/")
    if not base:
        return json.dumps({"error": "EXAMPLE_API_BASE is not set in this profile's .env"})
    path = "/" + str(args.get("path", "")).lstrip("/")
    try:
        with urllib.request.urlopen(base + urllib.parse.quote(path, safe="/?=&"), timeout=20) as r:
            data = json.loads(r.read().decode())
    except Exception as e:  # noqa: BLE001
        return json.dumps({"error": f"{type(e).__name__}: {e}"})
    return json.dumps(data, ensure_ascii=False)[:12000]   # keep tool output small


def register(ctx):
    ctx.register_tool(
        name="example_api_get",
        toolset="example_api",
        schema={"name": "example_api_get",
                "description": "Read live data from our API. Use it before answering anything about current conditions.",
                "parameters": {"type": "object",
                               "properties": {"path": {"type": "string", "description": "API path, e.g. /status"}},
                               "required": ["path"]}},
        handler=example_api_get,
    )
