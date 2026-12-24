# Agent Skill setup

[中文](../zh/agents.md)

Choose one guide for each agent. The service checks permissions on every call.

| Who will use it? | Guide | When to update |
| --- | --- | --- |
| An agent learning the standard commands | Bundled Skill below | When upgrading Finance MCP |
| An agent with a restricted account | [Generate through the service](#generate-a-skill-for-the-current-caller) | When the role or visible jobs change |
| A local deployment owner | [Generate locally](#generate-a-local-guide) | When the address or defaults change |

## Install the bundled Skill

Choose the [English](../../finance_mcp/builtin/skills/finance-mcp/SKILL.md) or [Chinese](../../finance_mcp/builtin/skills/finance-mcp_zh/SKILL.md) edition. Save just the selected file as `finance-mcp/SKILL.md` in the agent’s skills directory and reload it. Both editions use `name: finance-mcp` and the same CLI commands and MCP arguments. See the [field notes](field-notes.md) for revisions, time zones and coverage.

In Python, `from finance_mcp import load_skill` lets an embedded agent read the Markdown body without the installation header or a running service. Use `load_skill("en")` for English (the default) or `load_skill("zh")` for Chinese. Regional tags such as `en-US` and `zh_CN` also work.

For a guide limited to the commands available to the current account, use `build_skill` below. Regenerate it when permissions change.

## Connect to the service

Follow the [quickstart](quickstart.md) to install. Skip this step for an existing server. Otherwise run the following in terminal A.

```sh
# HTTP  http://127.0.0.1:8080
# MCP   http://127.0.0.1:8080/mcp
# Optional on loopback. Uncomment and replace the token to enable authentication.
# export FLOWLLM_TOKEN="<your-private-token>"

# Host and port are optional. For these defaults, run finance-mcp start.
finance-mcp start service.host=127.0.0.1 service.port=8080
```

The catalog and news examples below need no token by default. [Configure authentication](configuration.md) for downloads, live quotes and Tushare partition reads and checks. For an authenticated server, set `FLOWLLM_TOKEN` in terminal B to the token assigned to the agent. For a custom address, set `FLOWLLM_URL` to the service root, such as `http://127.0.0.1:8090`.

## Choose CLI or MCP

Try a read-only query in terminal B. Look for saved articles in `answer.items`. An empty list means no articles matched. The reader position stays unchanged.

```sh
finance-mcp health_check
finance-mcp news_catalog
finance-mcp news_read source=cls limit=5
```

| Interface | Setup | Test |
| --- | --- | --- |
| CLI | Make `finance-mcp` available in the agent’s environment and set the URL and token if needed | `finance-mcp news_read source=cls limit=5` |
| MCP | Streamable HTTP · `http://127.0.0.1:8080/mcp` · Set a Bearer token if required | `news_read` · `{"source":"cls","limit":5}` |

If the service allows downloads, try this request.

> Download the latest CLS news. Summarize five articles with timestamps and source links. Preserve my reading position.

Check the call log for `news_download` followed by `news_read source=cls limit=5` without `consumer`. With read-only access, query saved data directly.

## Generate a skill for the current caller

Choose the user’s preferred language when calling FlowLLM’s `build_skill`. The bundled file you installed does not change the service setting. Command names, parameter names and JSON keys stay the same.

- `language=en` generates English and `language=zh` generates Chinese. An explicit choice applies to that request only.
- If omitted, FlowLLM uses the server’s `skill.language` setting, which defaults to `en`. For example, start the service in terminal A with `finance-mcp start skill.language=zh`. Running `finance-mcp build_skill` in terminal B will then return Chinese. FlowLLM has no access to the conversation.

Run the following in terminal B. The client saves the Markdown at the `--output` path.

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

Copy the generated `.finance-mcp/generated-skills/finance-mcp/` folder to the agent’s skills directory and reload its skills.

## Generate a local guide

To include the deployment address and non-sensitive parameter defaults, generate locally using the server configuration. Keep tokens in the agent’s environment. Add `--config app.yaml` if needed. This requires no service or provider access. Headings, table labels and Finance MCP job descriptions follow the selected language. FlowLLM validates the local CLI examples without running them.

```sh
finance-mcp run build_skill language=en --output .finance-mcp/local-skills/finance-mcp/SKILL.md
```

The repository’s `skills/` symlink exposes both editions. Save generated guides outside that directory to avoid overwriting the source files. The service checks permissions on each call.

If you started the service for this example, run `finance-mcp daemon stop` from the launch directory when finished.

[Four interfaces](api.md) · [Role tokens](configuration.md) · [Documentation](index.md)
