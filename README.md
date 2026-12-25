# expense-tracker-mcp-server

An MCP server built with [FastMCP](https://github.com/PrefectHQ/fastmcp).

## Environment

Create a `.env` file:

```env
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
FASTMCP_SERVER_BASE_URL=https://<public-server-domain>
ENABLE_AUTH=true
LOCAL_USER_ID=00000000-0000-0000-0000-000000000001
CONFIRMATION_TTL_SECONDS=300
MCP_TRANSPORT=http
MCP_HOST=0.0.0.0
MCP_PORT=8000
MCP_PATH=/mcp
```

`ENABLE_AUTH=false` can be used for local testing without OAuth. In that mode, tools use `LOCAL_USER_ID` (must be a UUID that exists in your Supabase auth users table).

The direct server entry point uses Streamable HTTP by default and listens on
`0.0.0.0:8000`. The MCP endpoint is `http://localhost:8000/mcp` locally or
`https://<public-server-domain>/mcp` when deployed. Hosting platforms that provide
a `PORT` environment variable are supported; `MCP_PORT` takes precedence when both
are set. Set `MCP_TRANSPORT=stdio` only for a local stdio process.

## Development

Run the server with the MCP Inspector:

```bash
uv run fastmcp dev inspector main.py
```

Run the server directly:

```bash
uv run python main.py
```

Then connect an MCP client to the Streamable HTTP endpoint at
`http://localhost:8000/mcp`. Keep `ENABLE_AUTH=true` for any public deployment and
set `FASTMCP_SERVER_BASE_URL` to the public origin (without `/mcp`).

Install the server in Claude Desktop:

```bash
uv run fastmcp install claude-desktop main.py
```

## Supabase OAuth consent page

The `consent` directory is a small Vite app for approving MCP OAuth requests.
Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` in the Vercel project
environment. Use the Supabase publishable or anon key, never the service-role key.
Both `VITE_` variables are embedded in the public browser bundle at build time.

For Vercel, use `consent` as the Root Directory, `npm run build` as the Build
Command, and `dist` as the Output Directory.

## Podman

Build:

```bash
podman build -t expense-tracker-mcp-server .
```

Run (loads root `.env`):

```bash
podman run --rm --env-file .env -p 8000:8000 expense-tracker-mcp-server
```

Podman Compose:

```bash
podman compose up --build
```

For a remote deployment, route HTTPS traffic to the container's `MCP_PORT`, expose
`/mcp`, and configure the public domain in `FASTMCP_SERVER_BASE_URL`. The container
is designed as a single process because pending mutation confirmations are stored
in memory.

## Implemented MCP tools

- `list_categories`
- `list_expenses`
- `preview_create_category`
- `confirm_create_category`
- `preview_add_expense`
- `confirm_add_expense`
- `preview_update_expense`
- `confirm_update_expense`
- `preview_delete_expense`
- `confirm_delete_expense`
- `reject_mutation`
- `summarize_expenses_by_category`
- `summarize_expenses_by_day`
- `expense_totals`

## Mutation confirmation workflow

Every category or expense mutation requires two tool calls:

1. Call the corresponding `preview_*` tool. It validates and resolves the operation
   but does not modify categories or expenses.
2. Show the returned message, details, and `confirmation_id` to the user.
3. After explicit approval, call the matching `confirm_*` tool with only that ID.
4. If the user declines, call `reject_mutation` with the ID.

A confirmation is valid for `CONFIRMATION_TTL_SECONDS`, belongs to the authenticated
user, and applies to the exact previewed values. An identical preview issued before
expiry reuses its confirmation ID, including after that confirmation has completed.
This makes accidental refreshes and retries idempotent. Creating a different preview
replaces the user's previous pending preview. Confirmation lifecycle state is stored
in memory, while completed expense confirmation IDs are also stored in Supabase.

### Confirmation storage

The pending confirmation records and active confirmation ID for each user are
currently stored in the `ConfirmationService` process memory. They are not written
to Supabase:

- Preview and reject operations do not write confirmation data to the database.
- Restarting the server invalidates all pending confirmations.
- Different server instances do not share pending confirmation state.

Expense creation writes the confirmation ID to `expenses` with a database uniqueness
constraint. Therefore, retries using the same confirmation ID return the same expense
instead of inserting a duplicate. Run the updated [Supabase SQL](supabase/queries.sql)
when upgrading an existing database.

This is suitable for a single-process deployment. A multi-instance deployment should
replace the in-memory store with shared storage, such as Redis or a dedicated
confirmation database table.
