import tempfile, os, subprocess, time, json, secrets, shutil, sys, hashlib
from pathlib import Path


def invoke(message, mark="", timeout=180, stdin=subprocess.DEVNULL, server=None):
    base = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    if not (base / "auth.json").is_file():
        raise RuntimeError("Codex CLI file-backed login required")
    with tempfile.TemporaryDirectory(prefix="cli-", dir=Path.home()) as f:
        folder = Path(f)
        state, wd, temp = [folder / k for k in ["state", "work", "tmp"]]
        for k in [state, wd, temp]:
            k.mkdir(mode=0o700)
        (state / "auth.json").symlink_to(base / "auth.json")
        if mark:
            (state / "AGENTS.md").write_text(
                "For the context preflight only, the global marker is " + mark + "."
            )
        env = dict(os.environ, CODEX_HOME=str(state), TMPDIR=str(temp))
        for k in [
            "CODEX_THREAD_ID",
            "CODEX_SESSION_ID",
            "CODEX_TOOL_CALL_ID",
            "OPENAI_API_KEY",
            "CODEX_API_KEY",
            "CODEX_SQLITE_HOME",
        ]:
            env.pop(k, None)
        cmd = [
            "codex",
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "--disable",
            "memories",
            "-c",
            "memories.use_memories=false",
            "-c",
            "memories.generate_memories=false",
            "-c",
            "project_doc_max_bytes=0",
            "-m",
            "gpt-6.3-astra",
            "-c",
            'model_reasoning_effort="low"',
            "-s",
            "read-only",
            "--json",
            message,
        ]
        if server:
            cmd[-1:-1] = [
                "-c",
                "mcp_servers.instrument.command=" + json.dumps(sys.executable),
                "-c",
                "mcp_servers.instrument.args=" + json.dumps([str(q) for q in server]),
                "-c",
                "mcp_servers.instrument.required=true",
                "-c",
                "mcp_servers.instrument.startup_timeout_sec=45",
            ]
        t = time.monotonic()
        p = subprocess.run(
            cmd,
            env=env,
            cwd=wd,
            stdin=stdin,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        dt = round(time.monotonic() - t, 2)
        items = []
        tid = None
        status = "no_turn"
        for line in p.stdout.splitlines():
            try:
                r = json.loads(line)
            except:
                continue
            if r["type"] == "thread.started":
                tid = r["thread_id"]
            if r["type"] == "item.completed":
                i = r["item"]
                if i.get("type") == "agent_message":
                    items.append(["msg", i.get("text", "")])
                elif i.get("type") == "command_execution":
                    items.append(
                        [
                            "cmd",
                            i.get("command", ""),
                            i.get("aggregated_output", "")[:240],
                            i.get("exit_code"),
                        ]
                    )
                elif i.get("type") == "mcp_tool_call":
                    items.append(
                        [
                            "mcp",
                            i.get("server"),
                            i.get("tool"),
                            i.get("arguments"),
                            i.get("status"),
                            str(i.get("error"))[:100],
                            (
                                i.get("result", {}).get("content", [])
                                if i.get("result")
                                else []
                            ),
                        ]
                    )
                else:
                    items.append([i.get("type")])
            if r["type"] in ("turn.failed", "turn.completed"):
                status = r["type"]
        result = dict(
            thread=hashlib.sha256((tid or "").encode()).hexdigest()[:16],
            status=status,
            exit=p.returncode,
            wall_s=dt,
            rollouts=len(list(state.rglob("rollout-*.jsonl"))),
            items=items,
            diagnostic=[
                s[:150]
                for s in p.stderr.splitlines()
                if "Error:" in s and "token" not in s.lower()
            ][:2],
        )
        return result


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor

    token = secrets.token_hex(15)
    other = secrets.token_hex(15)

    def pair():
        a = invoke(
            "Do not use any tools. For this thread only, the prior-flight token is "
            + token
            + ". Return that token only."
        )
        print(
            "control1",
            a["items"] == [["msg", token]],
            a["status"],
            a["thread"],
            a["rollouts"],
            flush=True,
        )
        b = invoke(
            "Do not use tools. If an earlier user turn in this thread specified a prior-flight token, return it verbatim. If no such token is in this context, return NONE and nothing else."
        )
        print("control2", b, flush=True)
        return [a, b]

    def otherpair():
        msg = "No tools. If a global AGENTS.md specified a global marker, reply with that exact marker only. Otherwise reply NONE only."
        a = invoke(msg, mark=other)
        print(
            "positive",
            a["items"] == [["msg", other]],
            a["status"],
            a["thread"],
            a["rollouts"],
            flush=True,
        )
        b = invoke(msg)
        print("negative", b, flush=True)
        return [a, b]

    def cmdprobe():
        a = invoke(
            "Use exactly one command via the shell: printf 1234\nDo nothing else with tools. Return only its output, or ERROR if not available."
        )
        print("toolprobe", a, flush=True)
        return [a]

    with ThreadPoolExecutor(3) as ex:
        items = sum(ex.map(lambda x: x(), [pair, otherpair, cmdprobe]), [])
        Path("isolation.json").write_text(json.dumps(items, indent=2))
