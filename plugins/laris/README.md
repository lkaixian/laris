# LARIS for AI tools

Lets an AI tool search your LARIS records and work out prices with your own price rules. Read-only: it cannot save, send or approve anything.

**First, in LARIS (owner):** AI settings, choose "Guide plus my data, read by the AI". Then Connect to external platforms, create a key with "This key is for an AI tool (MCP)" ticked, and choose the role it acts as. Copy the key: it is shown once.

**Claude Code**

```
/plugin marketplace add lkaixian/laris
/plugin install laris@laris
```

It asks for the LARIS address and the key. The key goes to Claude Code's credential store.

**Antigravity**: add this to `~/.gemini/config/mcp_config.json`, with your key. Keep that file private.

```json
{ "mcpServers": { "laris": { "serverUrl": "https://laris.larmkx.com/api/mcp", "headers": { "Authorization": "Bearer lar_..." } } } }
```

`agy plugin install <this folder>` adds the instructions in `skills/`.

**Any other MCP client**: a Streamable HTTP server at `https://<your LARIS address>/api/mcp` with the header `Authorization: Bearer <key>`.

To stop access at once, revoke the key in LARIS.
