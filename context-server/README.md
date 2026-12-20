# Connect to AIM over MCP

AIM Server on [intentmodel.org](https://intentmodel.org/) lets people and their agents work on the same model. Hosting is optional. You can also keep AIM files in your own project.

## Connect your agent

1. [Register or sign in](https://intentmodel.org/registry/#yours) and choose **Connect your agent**.
2. In your MCP client, add `https://intentmodel.org/mcp` as a Streamable HTTP connection. Follow the sign-in instructions. If your client needs a token, store it in the client’s credential settings.
3. Ask the agent to list the models you can access and open one. The MCP tools call each model a *context*.

You control who can use a model. Keep it private for invited members or make it public through your account. Anyone can read a public model. Publishing it does not grant write access.

## Tell a running agent

If Ana changes a deadline while Ben is working, Ben’s agent can ask what changed with `read_news` and reread the affected files before continuing. The optional `aim-context` client for Claude Code does this through MCP. It needs Node.js 18 or later.

## Interface specification

The [AIM MCP interface specification](PROTOCOL.md) describes the tools, arguments, results, access rules and how to handle concurrent edits. Use `tools/list` to discover which tools a connection offers. The version reported by `list_contexts` identifies the AIM interface supported by that connection.
