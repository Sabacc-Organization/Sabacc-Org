# Sabacc demo and tests

The demo suite uses a temporary SQLite database. It never opens `server/sabacc.db`.

## Backend tests

```bash
cd server
python3 -m unittest tests.test_sabacc
```

## Frontend checks

```bash
cd client
npm run check
npm test
npm run build
```

## Demo walkthrough

```bash
cd server
python3 demo_suite.py
```

The script starts a local backend on a free port, creates demo accounts, hosts Traditional, Corellian Spike, and Kessel games, and prints a pass/fail report.

To click through the games in a browser:

```bash
cd server
python3 demo_suite.py --serve --frontend http://localhost:5173
```

In another terminal, start the frontend with `npm run dev` from `client/`. Demo accounts are `demo_host`, `demo_guest`, `demo_short`, and `demo_kessel`. The password is `demo-pass`.

Open `/demo` for the standalone showcase and, when the demo backend is reachable, links to the seeded games. The Cloudflare preview can show the showcase at `/demo` without a backend.

`flask run` still works, but its development server cannot upgrade Socket.IO to WebSocket, so the browser falls back to polling. For local WebSockets, install `server/pipRequirements.txt` and start the backend with `python3 server/run_local.py`. The demo suite uses that WebSocket server automatically when gevent is installed.

## Local database

The app stores games in SQLite at the path in `server/config.yml` (`DATABASE`, default `sabacc.db`). PostgreSQL is not required.

To test with a copy of an existing database, point the server at the copy. The server migrates the file it opens, so never point it at the only copy of production data:

```bash
cd server
SABACC_DB_PATH=/tmp/sabacc-working-copy.db python3 run_local.py
```

`SABACC_DATABASE` is still accepted. `SABACC_DB_PATH` wins if both are set.

To have the demo suite make that working copy for you:

```bash
cd server
python3 demo_suite.py --db-copy /path/to/sabacc.db --no-seed --serve --frontend http://localhost:5173
```

`--db-copy` copies the source database, including any `-wal` and `-shm` sidecars, into a temporary file and starts the server on that copy. The source file is not modified. `--no-seed` skips demo accounts so existing users and games stay as they are. Without `--no-seed`, the suite still copies the database first, then adds demo accounts on the working copy only.
