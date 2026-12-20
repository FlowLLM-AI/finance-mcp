# Generate a command guide

[中文](../zh/agents.md)

Start with [the bundled Skill and field notes](field-notes.md) for data interpretation. Then generate a separate guide for the commands your agent can use. It reflects the caller’s permissions at generation time.

Follow the [quickstart](quickstart.md) to install. Skip this step for an existing server. Otherwise run the following in terminal A.

```sh
# HTTP  http://127.0.0.1:8080
# MCP   http://127.0.0.1:8080/mcp
# Optional on loopback. Uncomment and replace the token to enable authentication.
# export FLOWLLM_TOKEN="<your-private-token>"

# Host and port are optional. For these defaults, run finance-mcp start.
finance-mcp start service.host=127.0.0.1 service.port=8080
```

The default local service needs no token. For an authenticated server, set `FLOWLLM_TOKEN` in terminal B to the token assigned to the agent. For a custom address, set `FLOWLLM_URL` to the service root, such as `http://127.0.0.1:8090`.

## Generate a skill for the current caller

Run this in terminal B. The client writes the Markdown returned by the service to the `--output` path. Choose `en` or `zh` for `language`.

<!-- example build -->

```sh
finance-mcp build_skill language=en --output .finance-mcp/generated-skills/finance-mcp/SKILL.md
```

Excerpt from the generated `SKILL.md`

```markdown
### `finance-mcp news_read`

Read news as of a cutoff or follow new versions by consumer or cursor.

| Parameter | Type | Required | Default |
|---|---|---|---|
| `days` | integer | No | — |
| `start` | string | No | — |
| `end` | string | No | — |
| `source` | string | Yes | — |
| `consumer` | string | No | — |
| `cursor` | string | No | — |
| `as_of` | string | No | — |
| `scheduled_day` | string | No | — |
| `limit` | integer | No | — |
```

The remote guide lists only commands and MCP tools visible to this identity. It omits the server address, custom examples and parameter defaults. A dash means the value is omitted. Generating a guide does not grant access or write tokens to the file.

## Choose CLI or MCP

Copy the generated `.finance-mcp/generated-skills/finance-mcp/` folder to the agent’s skills directory and reload its skills. Configure one interface for the agent.

| Interface | Setup | Test |
| --- | --- | --- |
| CLI | Make `finance-mcp` available in the agent’s environment and set the URL and token if needed | `finance-mcp news_read source=cls limit=5` |
| MCP | Streamable HTTP · `http://127.0.0.1:8080/mcp` · Set a Bearer token if required | `news_read` · `{"source":"cls","limit":5}` |

If the service allows downloads, try this request.

> Download the latest CLS news. Summarize five articles with timestamps and source links. Preserve my reading position.

Check the call log for `news_download` followed by `news_read source=cls limit=5` without `consumer`. With read-only access, query saved data directly. If you started the service for this example, run `finance-mcp daemon stop` from the launch directory when finished.

## Local generation and the bundled skill

To include the deployment address and non-sensitive parameter defaults, generate locally using the server configuration. Keep tokens in the agent’s environment. Add `config=app.yaml` if needed. This requires no service or provider access. The Chinese guide uses Chinese headings and table headers while keeping Finance MCP job descriptions in English.

```sh
finance-mcp start job=build_skill language=en --output .finance-mcp/local-skills/finance-mcp/SKILL.md
```

For field notes, copy the entire [bundled skill](../../finance_mcp/builtin/skills/finance-mcp/), including the notes on [CLS revisions](../../finance_mcp/builtin/skills/finance-mcp/references/news.md), [Tushare coverage](../../finance_mcp/builtin/skills/finance-mcp/references/tushare.md) and [UTC day boundaries](../../finance_mcp/builtin/skills/finance-mcp/references/market.md) in `references/`. The repository’s `skills/` links to this directory. Keep generated guides in a separate location to avoid overwriting it.

[Four interfaces](api.md) · [Role tokens](configuration.md) · [Documentation](index.md)
