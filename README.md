# Local AI Developer Agent

A terminal chat agent built with the OpenAI Agents SDK and a local MCP filesystem server.

## Run

```sh
cd ~/my-ai-agent
source .venv/bin/activate
python main.py
```

## Configuration

Set `OPENAI_API_KEY` in the terminal or create a local `.env` file:

```sh
OPENAI_API_KEY=your_new_key
```

Do not commit `.env`. It is excluded by `.gitignore`.

## Safety

- The MCP server can access only `~/my-ai-agent/workspace`.
- Read operations do not require approval.
- Create, write, edit, move, copy, and delete operations require terminal approval.
- Type `exit`, `quit`, or `q` to shut down.

## Recreate the environment

```sh
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install --python .venv/bin/python -r requirements.txt
```
