# Job Tracker MCP Server

An MCP server that stores job applications in PostgreSQL (Neon free tier) and exposes them to Claude.

## What it provides

**Tools**
- `add_application(company, location, applied, status, stage)`
- `update_application(id, applied, status, stage)`
- `list_applications(applied, status)`

**Resource**
- `tracker://summary`: counts by Applied flag and by Status

## Run locally

```bash
pip install -r requirements.txt
export DATABASE_URL="postgresql://...your Neon connection string..."
python tracker_mcp.py
```

The server listens on `http://localhost:8000/mcp`. Test it with the MCP Inspector:

```bash
npx @modelcontextprotocol/inspector
```

## Deploy to Render (free tier)

1. Push this folder to a GitHub repo.
2. In Render, create a Web Service from the repo.
3. Build command: `pip install -r requirements.txt`
4. Start command: `python tracker_mcp.py`
5. Add `DATABASE_URL` under Environment.

## Security

The deployed server is public. Add authentication before connecting it to Claude. Check the current Claude docs for how remote MCP servers handle auth.
