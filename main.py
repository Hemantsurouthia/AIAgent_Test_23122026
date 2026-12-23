import asyncio
import os
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

from agents import Agent, Runner
from agents.mcp import MCPServerStdio, create_static_tool_filter


PROJECT_DIR = Path(__file__).resolve().parent
WORKSPACE_DIR = PROJECT_DIR / "workspace"

WRITE_TOOLS = {
    "create_directory",
    "write_file",
    "append_file",
    "edit_file",
    "move_file",
    "copy_file",
    "delete_file",
    "delete_directory",
}

READ_TOOLS = {
    "read_file",
    "read_text_file",
    "read_media_file",
    "read_multiple_files",
    "list_directory",
    "list_directory_with_sizes",
    "directory_tree",
    "search_files",
    "get_file_info",
    "list_allowed_directories",
}


def require_terminal_approval(_run_context, _agent, tool) -> bool:
    """Require approval for every mutating filesystem MCP tool."""
    return tool.name in WRITE_TOOLS


async def main() -> int:
    load_dotenv(PROJECT_DIR / ".env")

    if not os.getenv("OPENAI_API_KEY"):
        print("ERROR: OPENAI_API_KEY is not set.")
        print("Set it in the terminal or create ~/my-ai-agent/.env containing:")
        print("OPENAI_API_KEY=your_new_key")
        return 1

    npx = shutil.which("npx")
    if not npx:
        print("ERROR: npx was not found on PATH.")
        print("Restart the terminal after installing Node.js, or run: source ~/.zshrc")
        return 1

    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)

    print("Starting local filesystem MCP server...")
    print(f"Allowed workspace: {WORKSPACE_DIR}")

    filesystem = MCPServerStdio(
        name="Local Filesystem",
        params={
            "command": npx,
            "args": [
                "-y",
                "@modelcontextprotocol/server-filesystem",
                str(WORKSPACE_DIR),
            ],
        },
        client_session_timeout_seconds=60,
        require_approval=require_terminal_approval,
        tool_filter=create_static_tool_filter(
            allowed_tool_names=sorted(READ_TOOLS | WRITE_TOOLS)
        ),
        cache_tools_list=True,
    )

    try:
        async with filesystem:
            tools = await filesystem.list_tools()
            print("MCP connected.")
            print("Available tools:")
            for tool in tools:
                print(f"  - {tool.name}")

            agent = Agent(
                name="Local Developer Agent",
                instructions=(
                    "You are a cautious local developer assistant. "
                    f"Only use filesystem tools inside {WORKSPACE_DIR}. "
                    "For read/list/search requests, use MCP tools directly. "
                    "Before changing or deleting files, explain what you will change. "
                    "Never modify anything outside the allowed workspace. "
                    "Be concise and report the exact file paths you created or changed."
                ),
                mcp_servers=[filesystem],
                mcp_config={
                    "convert_schemas_to_strict": True,
                    "include_server_in_tool_names": True,
                    "failure_error_function": None,
                },
            )

            print("\nReady. Type 'exit' or press Ctrl+C to quit.")
            while True:
                try:
                    prompt = await asyncio.get_running_loop().run_in_executor(
                        None, input, "You: "
                    )
                except (EOFError, KeyboardInterrupt):
                    print("\nShutting down...")
                    break

                if prompt.strip().lower() in {"exit", "quit", "q"}:
                    print("Shutting down...")
                    break
                if not prompt.strip():
                    continue

                try:
                    result = await Runner.run(agent, prompt)
                    while result.interruptions:
                        state = result.to_state()
                        for interruption in result.interruptions:
                            tool_name = interruption.name or "unknown MCP tool"
                            arguments = interruption.arguments or "{}"
                            print(f"\nApproval required: {tool_name}")
                            print(f"Arguments: {arguments}")
                            answer = await asyncio.get_running_loop().run_in_executor(
                                None,
                                input,
                                "Approve this file operation? [y/N]: ",
                            )
                            if answer.strip().lower() in {"y", "yes"}:
                                state.approve(interruption, always_approve=False)
                            else:
                                state.reject(
                                    interruption,
                                    rejection_message="The user rejected this filesystem operation.",
                                )
                        result = await Runner.run(agent, state)

                    print(f"Agent: {result.final_output}\n")
                except Exception as exc:
                    print(f"ERROR: Agent run failed: {exc}", file=sys.stderr)

    except Exception as exc:
        print(f"ERROR: Could not start or connect to the MCP server: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except KeyboardInterrupt:
        print("\nShutting down...")
        raise SystemExit(0)
