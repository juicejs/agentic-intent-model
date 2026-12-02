# The AIM context server

Run your own: workspaces of AIM models that you, the people you work with and your agents read and write together, live, over MCP. [The protocol](PROTOCOL.md) is what every context server keeps, so an agent written against one works against any; this server is its reference implementation.

A context server keeps files and serves them, and nothing more. It records who wrote each change and what each file held before, and it refuses a write that would overwrite someone else's newer change. It never checks, corrects or interprets what is written, and it calls no AI model: the AIM work is done by the agents.

## Run it

With Docker, from the published image:

```bash
docker run -d --name aim-context-server -p 8080:8080 -v aim-context-data:/app/data juiceservices/aim-context-server
```

The data lives in the volume at `/app/data`; keep it. To build the image yourself instead, clone the repository and run `docker build -t aim-context-server context-server`.

Or with Node 22 or later, from a clone of the repository:

```bash
cd context-server && npm ci && npm start
```

## Let people in

Nobody can connect until you make them a token. Make a workspace, then one token per person:

```bash
docker exec aim-context-server aim-context-server workspace add "Launch plan"
```

```bash
docker exec aim-context-server aim-context-server token add --name Anna --workspace launch-plan
```

The token is shown once. Without Docker, run the same commands as `node src/cli.js …` in `context-server/`, with `INTENTMODEL_DATA` pointing at the data folder. The commands below are written without that prefix.

| Command | What it does |
|---|---|
| `workspace add <name>` | Start a workspace; prints its id. |
| `workspace list` | Every workspace, whether it is public, and who reaches it. |
| `workspace public <id> on\|off` | Public: anyone may read every file in it, and any agent may read it. Only its own people write. |
| `token add --name <name> [--workspace <id>]…` | A person and their token, shown once. |
| `token list` | Every person, the start of their token, and the workspaces they reach. |
| `token grant <name> <workspace>` / `token revoke …` | Let a person into a workspace, or take them out. |
| `token end <name>` | The token stops working at once. |

A running server picks up every change on its next request. An agent may also start a workspace of its own (`start_workspace`), which its person then owns.

## Connect an agent

Claude Code:

```bash
claude mcp add --transport http --scope user intentmodel http://localhost:8080/mcp --header "Authorization: Bearer <token>"
```

Any other agent: an MCP server over streamable HTTP at `http(s)://<host>/mcp`, sending the header `Authorization: Bearer <token>` with every request. The server tells the agent, when it connects, where the specification is, how a workspace is laid out and how to work. Put the server behind HTTPS before anyone connects over a network.

## Files that are not AIM

A workspace also keeps PDFs, images, spreadsheets and any other file its model refers to, byte for byte, up to `INTENTMODEL_MAX_FILE_MB` each.

- **Upload:** an agent writes one with `write_change` (`{ path, base64 }`), or anyone with a token uploads it over HTTP:

  ```bash
  curl -X PUT --data-binary @contract.pdf -H "Authorization: Bearer <token>" -H "X-Based-On: <state>" http://localhost:8080/files/launch-plan/root/sales/contract.pdf
  ```

- **List:** `read_model` lists each such file with its size and hash.
- **Read:** `read_file` gives its bytes, as does `GET /files/<workspace>/<path>`.

## Addresses

| Address | What it is |
|---|---|
| `POST /mcp` | The agents' surface (MCP, streamable HTTP), with `Authorization: Bearer <token>`. |
| `GET /files/<workspace>/<path>` | One file's bytes: a token is needed unless the workspace is public. |
| `PUT /files/<workspace>/<path>` | Upload one file as it is; `X-Based-On` names the state it is based on. |
| `GET /public[?q=]` | The public workspaces, for anyone, with a search over their names and root files. |
| `GET /public/<workspace>` | One public workspace, with every file. |
| `GET /healthz` | `ok` |
| `GET /` | A short page saying what the server is and how an agent connects. |

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `INTENTMODEL_DATA` | `./data` (`/app/data` in Docker) | The data folder. |
| `PORT` | `8080` | The port to listen on. |
| `HOST` | `0.0.0.0` | The address to listen on. |
| `INTENTMODEL_MAX_FILE_MB` | `25` | The largest file the server takes, in megabytes. |
| `INTENTMODEL_SPEC_URL` | `https://intentmodel.org/specification.md` | The specification agents are told to read. |

## Where the data is

Everything is in the data folder, as plain files you can read, and back up by copying the folder:

```text
data/
├── people.json                  who may connect: names, token hashes (never tokens), workspaces
└── workspaces/<id>/
    ├── workspace.json           name, owner, public or not
    ├── changes.jsonl            every change, one line each: when, by whom, each file and what it was before
    ├── objects/<sha256>         every version of every file, never changed
    └── files/…                  the files as they stand now, exactly as written
```

The log (`changes.jsonl`) is the record. `files/` is a mirror of it, kept for you to read, copy or put under git, and rebuilt from the log whenever it differs. Change the model through the server, not by editing `files/`. One server process owns a data folder at a time.

## Tests

```bash
cd context-server && npm test
```

The tests run the protocol against a real server, as an agent sees it.

## The image

The workflow `.github/workflows/context-server.yml` runs the tests and builds the image on every pull request that touches `context-server/`, and on every push to `master` publishes `juiceservices/aim-context-server` on Docker Hub, as `latest` and `sha-<commit>`, for `linux/amd64` and `linux/arm64`. The image runs `node src/server.js` as the `node` user (1000:1000), with the server in `/app`, its page in `/app/web` and its data in `/app/data`.

## License

MIT, as the rest of this repository.
