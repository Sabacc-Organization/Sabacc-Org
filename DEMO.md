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

## Local database

The app stores games in SQLite at the path in `server/config.yml` (`DATABASE`, default `sabacc.db`). PostgreSQL is not required.
