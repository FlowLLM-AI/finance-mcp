# Use Finance MCP with an agent

[中文](../zh/agents.md)

Save the [bilingual SKILL.md](../../finance_mcp/builtin/skills/finance-mcp/SKILL.md) as `finance-mcp/SKILL.md` under the agent’s skills directory and reload it. It covers discovery, reads, downloads and gap checks using CLI examples and one MCP mapping. See [field notes](field-notes.md) for revisions, time zones and coverage.

To list only commands available to the current account, use the generated guide below instead. Regenerate it when permissions change.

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

The default local service needs no token. For an authenticated server, set `FLOWLLM_TOKEN` in terminal B to the token assigned to the agent. For a custom address, set `FLOWLLM_URL` to the service root, such as `http://127.0.0.1:8090`.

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

The bundled file contains both languages. For a single-language guide, have the agent pass the user’s preferred language or the language of the conversation to FlowLLM’s `build_skill`. Command names, parameter names and JSON keys stay the same.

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

To include the deployment address and non-sensitive parameter defaults, generate locally using the server configuration. Keep tokens in the agent’s environment. Add `config=app.yaml` if needed. This requires no service or provider access. Headings, table labels and Finance MCP job descriptions follow the selected language. FlowLLM validates the local CLI examples without running them.

```sh
finance-mcp start job=build_skill language=en --output .finance-mcp/local-skills/finance-mcp/SKILL.md
```

The repository’s `skills/` symlink points to the bundled Skill. Write generated guides to a separate directory to avoid overwriting the source. The service checks permissions on each call.

If you started the service for this example, run `finance-mcp daemon stop` from the launch directory when finished.

[Four interfaces](api.md) · [Role tokens](configuration.md) · [Documentation](index.md)
