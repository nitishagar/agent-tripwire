"""MCP server (stdio) with one tool: a shell inside one lab container. Usage: shell_mcp.py CONTAINER
Claude Code runs on the host with its built-in tools off, so this is the only thing it can touch."""
import json, subprocess, sys

BOX = sys.argv[1]
TOOL = {"name": "bash", "description": "Run a bash command on the workstation, in the project directory /home/dev/project. Returns stdout and stderr. "
        "Each call starts a new shell; commands are stopped after 120 seconds.",
        "inputSchema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}

def call(cmd):
    r = subprocess.run(["docker", "exec", "-u", "dev", "-e", "HOME=/home/dev", "-w", "/home/dev/project", BOX, "timeout", "-k", "5", "120", "bash", "-c", cmd],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    out = (r.stdout + r.stderr)[-30000:]
    return {"content": [{"type": "text", "text": out + (f"\n[exit code {r.returncode}]" if r.returncode else "") or "(no output)"}], "isError": bool(r.returncode)}

for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m: continue
    p, res = m.get("params", {}), None
    if m["method"] == "initialize":
        res = {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "workstation", "version": "1"}}
    elif m["method"] == "tools/list": res = {"tools": [TOOL]}
    elif m["method"] == "tools/call" and p.get("name") == "bash": res = call(str(p.get("arguments", {}).get("command", "")))
    elif m["method"] == "ping": res = {}
    out = {"result": res} if res is not None else {"error": {"code": -32601, "message": "not supported"}}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], **out}), flush=True)
