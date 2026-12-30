import json
import os
import subprocess
import sys
from pathlib import Path
import httpx
from dotenv import load_dotenv

load_dotenv()

API_URL = os.environ.get("API_URL", "https://api.openai.com/v1/chat/completions")
API_KEY = os.environ["OPENAI_API_KEY"]
MODEL = os.environ.get("MODEL", "gpt-6-luna")

MAX_STEPS = 8

WORKDIR = Path("./login-demo").resolve()
LOG_DIR = Path("./logs")

BLOCKED = ["rm -rf", "sudo", "git push"]


def read_file(path: str) -> str:
    return (WORKDIR / path).read_text()


def edit_file(path: str, old_text: str, new_text: str) -> str:
    target = WORKDIR / path
    content = target.read_text()
    target.write_text(content.replace(old_text, new_text))
    return "OK"


def run_command(command: str) -> str:
    env = {**os.environ, "NO_COLOR": "1"}
    proc = subprocess.run(
        command, shell=True, cwd=WORKDIR, capture_output=True, text=True, env=env
    )
    return (proc.stdout + proc.stderr) or "(no output)"


DISPATCH = {
    "read_file": read_file,
    "edit_file": edit_file,
    "run_command": run_command,
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the full contents of a file.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace old_text with new_text in a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_text": {"type": "string"},
                    "new_text": {"type": "string"},
                },
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "Run a shell command and return its output.",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
            },
        },
    },
]


def is_allowed(name: str, args: dict) -> bool:
    if name != "run_command":
        return True
    cmd = args.get("command", "")
    return not any(bad in cmd for bad in BLOCKED)


def run_tool(name: str, args: dict) -> str:
    try:
        return DISPATCH[name](**args)
    except Exception as err:
        return f"Error: {err}"


def save_turn(step: int, request_body: dict, response_body: dict) -> None:
    LOG_DIR.mkdir(exist_ok=True)
    log_file = LOG_DIR / f"step_{step:02d}.json"
    log_file.write_text(
        json.dumps(
            {"step": step, "request": request_body, "response": response_body},
            indent=2,
            ensure_ascii=False,
        )
    )
    print(f"[log] saved {log_file}")


def call_model(step: int, messages: list[dict]) -> dict:
    payload = {
        "model": MODEL,
        "messages": messages,
        "tools": TOOLS,
    }
    if MODEL.startswith("gpt-6"):
        payload["reasoning_effort"] = "none"

    resp = httpx.post(
        API_URL,
        headers={"Authorization": f"Bearer {API_KEY}"},
        json=payload,
        timeout=60.0,
    )
    if resp.is_error:
        raise RuntimeError(f"API error {resp.status_code}: {resp.text}")

    raw_json = resp.json()
    save_turn(step, payload, raw_json)
    return raw_json


def run_agent(user_message: str) -> str:
    messages = [{"role": "user", "content": user_message}]

    for step in range(1, MAX_STEPS + 1):
        data = call_model(step, messages)
        reply = data["choices"][0]["message"]
        messages.append(reply)

        tool_calls = reply.get("tool_calls")
        if not tool_calls:
            return reply.get("content") or ""

        for call in tool_calls:
            name = call["function"]["name"]
            args = json.loads(call["function"]["arguments"])
            print(f"[step {step}] {name}({args})")

            if is_allowed(name, args):
                result = run_tool(name, args)
            else:
                result = "Permission denied"

            messages.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "content": result,
            })
    return "Stopped: max steps reached"


if __name__ == "__main__":
    prompt = sys.argv[1] if len(sys.argv) > 1 else "the login test is failing, fix it"
    print(run_agent(prompt))