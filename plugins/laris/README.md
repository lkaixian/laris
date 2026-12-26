# LARIS for AI tools

Lets an AI tool search your LARIS records and work out prices with your own price rules. Read-only: it cannot save, send or approve anything.

You need no key. The tool opens LARIS in your browser, you sign in as the owner, choose what it may use and press **Allow**.

**Claude Code**: run this once, then type `/mcp`, choose laris and Authenticate.

```
claude mcp add --transport http --scope user laris https://laris.larmkx.com/api/mcp
```

Or install this plugin, which also brings the instructions in `skills/`:

```
/plugin marketplace add lkaixian/laris
/plugin install laris@laris
```

Then type `/mcp`, choose laris and Authenticate, the same as above. You sign in once; Claude Code keeps the sign-in.

**Claude** (web, desktop, phone): in the settings for connectors, add a custom connector with the address `https://laris.larmkx.com/api/mcp`.

**Antigravity**: add this to `~/.gemini/config/mcp_config.json`, then open MCP Servers, choose laris and Authenticate.

```json
{ "mcpServers": { "laris": { "serverUrl": "https://laris.larmkx.com/api/mcp" } } }
```

`agy plugin install <this folder>` adds the instructions in `skills/`.

**Your own Enterprise server**: use its address instead of `laris.larmkx.com`.

**Several businesses**: press "Allow, then add another business" and sign in to the next one. The tool then asks which business you mean.

**A tool that cannot open a browser**: in LARIS, Connect to external platforms, create a key with "This key is for an AI tool (MCP)" ticked, and send it as `Authorization: Bearer lar_...`.

## Make it your own

Most of it needs no file. In LARIS, open **Connect to external platforms**:

| You want | Where |
|---|---|
| Your own commands, for example `/week-plan` or `/price-reply` | Your own commands. Write what the tool should do; a word in curly brackets such as `{product}` is asked for each time. In Claude Code type `/` and the name |
| Only some tools or kinds of records | AI tools, Change |
| Your own instructions, for example "answer in Malay" | AI tools, Change, Your own instructions |

A change there reaches every connected tool at once. `list_orders` (what is due, late or unpaid, without customer names) is off until the owner ticks it.

To go further, copy this folder: change `skills/laris/SKILL.md`, or add a folder with its own `SKILL.md` beside it. It is open source (Apache-2.0).

To change, pause or stop a tool: LARIS, Connect to external platforms, AI tools.
