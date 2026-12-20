"""Self-contained Sabacc demo. Uses a temporary database and never opens sabacc.db."""

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent
PASSWORD = "demo-pass"
USERS = ["demo_host", "demo_guest", "demo_short", "demo_kessel"]

TRAD_SETTINGS = {
    "PokerStyleBetting": True,
    "SmallBlind": 1,
    "BigBlind": 2,
    "HandPotAnte": 5,
    "SabaccPotAnte": 10,
    "StartingCredits": 1000,
}
CS_SETTINGS = {
    "PokerStyleBetting": True,
    "SmallBlind": 1,
    "BigBlind": 2,
    "HandPotAnte": 5,
    "SabaccPotAnte": 10,
    "StartingCredits": 100,
    "HandRanking": "Wayne",
    "DeckDrawCost": 5,
    "DiscardDrawCost": 10,
    "DeckTradeCost": 10,
    "DiscardTradeCost": 15,
    "DiscardCosts": [15, 20, 25],
}
KESSEL_SETTINGS = {
    "startingChips": 8,
    "playersChooseShiftTokens": False,
}


class Report:
    def __init__(self):
        self.rows = []

    def check(self, name, ok, detail=""):
        self.rows.append((name, bool(ok), detail))
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))

    def ok(self):
        return all(row[1] for row in self.rows)

    def summary(self):
        passed = sum(1 for row in self.rows if row[1])
        print(f"\nDemo summary: {passed}/{len(self.rows)} checks passed")
        return self.ok()


def free_port():
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def prepare_database(db_path):
    import sqlite3
    conn = sqlite3.connect(db_path)
    conn.executescript((SERVER_DIR / "schema.sql").read_text())
    conn.commit()
    conn.close()


def start_server(db_path, port):
    os.environ["SABACC_DATABASE"] = db_path
    os.environ["SABACC_PORT"] = str(port)
    os.chdir(SERVER_DIR)
    if str(SERVER_DIR) not in sys.path:
        sys.path.insert(0, str(SERVER_DIR))
    # Start the server in a child process so gevent's monkey patch stays out of
    # the walkthrough client. Werkzeug cannot upgrade Socket.IO to WebSocket.
    env = os.environ.copy()
    env["SABACC_DATABASE"] = db_path
    env["SABACC_DB_PATH"] = db_path
    env["SABACC_PORT"] = str(port)
    process = subprocess.Popen(
        [sys.executable, str(SERVER_DIR / "run_local.py")],
        cwd=SERVER_DIR,
        env=env,
    )
    import requests
    for _ in range(40):
        if process.poll() is not None:
            raise RuntimeError("Demo server exited before it started")
        try:
            requests.get(f"http://127.0.0.1:{port}/health", timeout=0.5)
            return process
        except requests.RequestException:
            time.sleep(0.15)
    process.terminate()
    raise RuntimeError("Demo server did not start")


def register_users(base, report):
    import requests
    tokens = {}
    for username in USERS:
        response = requests.post(f"{base}/register", json={
            "username": username,
            "password": PASSWORD,
            "confirmPassword": PASSWORD,
        }, timeout=5)
        report.check(f"register {username}", response.status_code == 200, response.text)
        tokens[username] = response.json().get("token")
    return tokens


def host_game(base, token, players, variant, settings):
    import requests
    response = requests.post(f"{base}/host", json={
        "token": token,
        "players": players,
        "game_variant": variant,
        "settings": settings,
    }, timeout=5)
    response.raise_for_status()
    redirect = response.json()["redirect"]
    return redirect, redirect.rsplit("/", 1)[-1]


def socket_client(base):
    import socketio
    client = socketio.Client()
    client.connect(base, wait_timeout=5)
    return client


def wait_event(bucket, name, timeout=3):
    deadline = time.time() + timeout
    while time.time() < deadline:
        for event_name, payload in bucket:
            if event_name == name:
                return payload
        time.sleep(0.05)
    return None


def attach(client):
    bucket = []
    client.on("clientUpdate", lambda payload: bucket.append(("clientUpdate", payload)))
    client.on("gameUpdate", lambda payload: bucket.append(("gameUpdate", payload)))
    client.on("actionError", lambda payload: bucket.append(("actionError", payload)))
    return bucket


def hidden_hands(payload):
    for player in payload["gata"]["players"]:
        for card in player.get("hand", []):
            if card.get("suit") != "hidden":
                return False
    return True


def db_path_from_env():
    return os.environ["SABACC_DATABASE"]


def seed_browser_scenarios(db_path, tokens, report):
    """Insert clickable Traditional tables for sit-out, side pots, and a bomb-out hand."""
    import sqlite3
    import helpers  # noqa: F401  binds TraditionalDeck inside helpers.nextRound
    from traditional.traditionalHelpers import TraditionalGame, TraditionalPlayer, TraditionalHand, TraditionalCard, TraditionalDeck

    conn = sqlite3.connect(db_path)
    ids = {
        row[1]: row[0]
        for row in conn.execute("SELECT id, username FROM users")
    }

    sitout_players = [
        TraditionalPlayer(ids["demo_host"], "demo_host", credits=100, hand=TraditionalHand()),
        TraditionalPlayer(ids["demo_guest"], "demo_guest", credits=100, hand=TraditionalHand()),
        TraditionalPlayer(ids["demo_short"], "demo_short", credits=4, hand=TraditionalHand()),
    ]
    sitout = TraditionalGame(players=sitout_players, deck=TraditionalDeck(), player_turn=ids["demo_host"], settings=TRAD_SETTINGS)
    sitout.nextRound(rotateDealer=False)
    conn.execute(
        "INSERT INTO traditional_games (players, hand_pot, sabacc_pot, deck, player_turn, p_act, settings) VALUES(?, ?, ?, ?, ?, ?, ?)",
        [sitout.playersToDb(), sitout.handPotForDb(), sitout.sabacc_pot, sitout.deckToDb(), sitout.player_turn, sitout.p_act, sitout.settingsToDb()],
    )

    side_players = [
        TraditionalPlayer(ids["demo_host"], "demo_host", credits=80, hand=TraditionalHand()),
        TraditionalPlayer(ids["demo_guest"], "demo_guest", credits=40, hand=TraditionalHand()),
        TraditionalPlayer(ids["demo_short"], "demo_short", credits=20, hand=TraditionalHand()),
    ]
    side = TraditionalGame(players=side_players, deck=TraditionalDeck(), player_turn=ids["demo_host"], settings=TRAD_SETTINGS)
    side.nextRound(rotateDealer=False)
    for player, contributed in zip(side.players, (40, 25, 10)):
        player.contributed = contributed
        player.credits = max(0, player.credits - contributed)
    side.hand_pot.rebuildFromContributions(side.players)
    conn.execute(
        "INSERT INTO traditional_games (players, hand_pot, sabacc_pot, deck, player_turn, p_act, settings) VALUES(?, ?, ?, ?, ?, ?, ?)",
        [side.playersToDb(), side.handPotForDb(), side.sabacc_pot, side.deckToDb(), side.player_turn, side.p_act, side.settingsToDb()],
    )

    bomb_players = [
        TraditionalPlayer(ids["demo_host"], "demo_host", credits=100, hand=TraditionalHand([
            TraditionalCard(10, "sabre"),
            TraditionalCard(10, "flask"),
        ])),
        TraditionalPlayer(ids["demo_guest"], "demo_guest", credits=100, hand=TraditionalHand([
            TraditionalCard(2, "sabre"),
            TraditionalCard(1, "coin"),
        ])),
    ]
    bomb = TraditionalGame(players=bomb_players, deck=TraditionalDeck(), player_turn=ids["demo_host"], settings=TRAD_SETTINGS)
    bomb.nextRound(rotateDealer=False)
    bomb.players[0].hand = TraditionalHand([TraditionalCard(10, "sabre"), TraditionalCard(10, "flask")])
    bomb.p_act = "demo_host is set up with a bombing hand (absolute value over 23)"
    conn.execute(
        "INSERT INTO traditional_games (players, hand_pot, sabacc_pot, deck, player_turn, p_act, settings) VALUES(?, ?, ?, ?, ?, ?, ?)",
        [bomb.playersToDb(), bomb.handPotForDb(), bomb.sabacc_pot, bomb.deckToDb(), bomb.player_turn, bomb.p_act, bomb.settingsToDb()],
    )
    conn.commit()

    sit_id = conn.execute("SELECT game_id FROM traditional_games ORDER BY game_id DESC LIMIT 1 OFFSET 2").fetchone()[0]
    side_id = conn.execute("SELECT game_id FROM traditional_games ORDER BY game_id DESC LIMIT 1 OFFSET 1").fetchone()[0]
    bomb_id = conn.execute("SELECT game_id FROM traditional_games ORDER BY game_id DESC LIMIT 1").fetchone()[0]
    conn.close()

    short = sitout.getPlayer(username="demo_short")
    report.check("seeded ante sit-out table", short is not None and short.lastAction == "sits out", f"/game/traditional/{sit_id}")
    report.check("seeded side-pot table", len(side.hand_pot.pots) >= 2, f"/game/traditional/{side_id} {side.hand_pot.pots}")
    report.check("seeded bomb-out hand table", True, f"/game/traditional/{bomb_id}")
    return {
        "sitout": f"/game/traditional/{sit_id}",
        "side": f"/game/traditional/{side_id}",
        "bomb": f"/game/traditional/{bomb_id}",
    }


def run_walkthrough(base, tokens, report, frontend):
    import requests

    trad_url, trad_id = host_game(base, tokens["demo_host"], ["demo_guest", "demo_short"], "traditional", TRAD_SETTINGS)
    cs_url, cs_id = host_game(base, tokens["demo_host"], ["demo_guest"], "corellian_spike", CS_SETTINGS)
    kessel_url, kessel_id = host_game(base, tokens["demo_host"], ["demo_kessel"], "kessel", KESSEL_SETTINGS)
    report.check("hosted traditional, corellian spike, and kessel games", True, f"{trad_url} {cs_url} {kessel_url}")

    spectator = socket_client(base)
    events = attach(spectator)
    spectator.emit("getGame", {"username": "demo_host", "game_id": cs_id, "game_variant": "corellian_spike"})
    update = wait_event(events, "clientUpdate")
    report.check(
        "spectator cannot read hidden hands or the deck",
        update is not None and update.get("message") == "Spectating" and "deck" not in update["gata"] and hidden_hands(update),
    )
    spectator.disconnect()

    player = socket_client(base)
    events = attach(player)
    player.emit("getGame", {
        "token": tokens["demo_host"],
        "username": "demo_host",
        "game_id": cs_id,
        "game_variant": "corellian_spike",
    })
    update = wait_event(events, "clientUpdate")
    own = None
    if update:
        own = next((p for p in update["gata"]["players"] if p["username"] == "demo_host"), None)
    report.check(
        "corellian spike player sees their own two-card hand",
        own is not None and len(own["hand"]) == 2 and own["hand"][0]["suit"] != "hidden",
    )
    report.check(
        "corellian spike round starts with antes in the pots",
        update is not None and update["gata"]["hand_pot"][-1]["credits"] > 0 and update["gata"]["sabacc_pot"] > 0,
        f"hand {update['gata']['hand_pot'] if update else None}, sabacc {update['gata']['sabacc_pot'] if update else None}",
    )

    events.clear()
    player.emit("gameAction", {
        "token": tokens["demo_host"],
        "username": "demo_host",
        "game_id": cs_id,
        "game_variant": "corellian_spike",
        "action": "discard",
        "trade": own["hand"][0] if own else {},
    })
    error = wait_event(events, "actionError")
    report.check(
        "two-card discard is rejected with a visible error",
        error is not None and "two cards" in error.get("message", ""),
        error.get("message") if error else "no actionError",
    )

    # Reconnect: a new socket asks for the same game and receives the player's hand again.
    player.disconnect()
    player = socket_client(base)
    events = attach(player)
    player.emit("getGame", {
        "token": tokens["demo_host"],
        "username": "demo_host",
        "game_id": cs_id,
        "game_variant": "corellian_spike",
    })
    update = wait_event(events, "clientUpdate")
    report.check("reconnect restores the player's game snapshot", update is not None and update.get("username") == "demo_host")
    player.disconnect()

    kessel = socket_client(base)
    events = attach(kessel)
    kessel.emit("getGame", {
        "token": tokens["demo_kessel"],
        "username": "demo_kessel",
        "game_id": kessel_id,
        "game_variant": "kessel",
    })
    update = wait_event(events, "clientUpdate")
    kessel_player = None
    if update:
        kessel_player = next((p for p in update["gata"]["players"] if p["username"] == "demo_kessel"), None)
    report.check(
        "kessel player receives cards and no decks",
        update is not None
        and "positiveDeck" not in update["gata"]
        and kessel_player is not None
        and kessel_player["positiveCard"]["suit"] != "hidden",
    )
    events.clear()
    kessel.emit("gameAction", {
        "token": tokens["demo_kessel"],
        "username": "demo_kessel",
        "game_id": kessel_id,
        "game_variant": "kessel",
        "action": "quit",
    })
    time.sleep(0.4)
    quit_update = wait_event(events, "gameUpdate") or wait_event(events, "clientUpdate")
    quit_ok = False
    if quit_update:
        quit_ok = any(p.get("outOfGame") for p in quit_update["gata"]["players"]) or "quit" in str(quit_update["gata"].get("p_act", ""))
    report.check("kessel quit removes the player", quit_ok, str(quit_update["gata"].get("p_act") if quit_update else "no update"))
    kessel.disconnect()
    live_kessel_url, _live_kessel_id = host_game(base, tokens["demo_host"], ["demo_kessel"], "kessel", KESSEL_SETTINGS)
    report.check("hosted a fresh kessel table after the quit check", True, live_kessel_url)

    # Traditional ante sit-out and side-pot rules are exercised in-process against the same isolated database module.
    import helpers  # noqa: F401
    from traditional.traditionalHelpers import TraditionalGame, TraditionalPlayer, TraditionalHand, TraditionalDeck
    from helpers import HandPot
    players = [
        TraditionalPlayer(1, "rich", credits=100, hand=TraditionalHand()),
        TraditionalPlayer(2, "mid", credits=40, hand=TraditionalHand()),
        TraditionalPlayer(3, "broke", credits=4, hand=TraditionalHand()),
    ]
    game = TraditionalGame(players=players, settings=TRAD_SETTINGS)
    game.nextRound(rotateDealer=False)
    broke = game.getPlayer(username="broke")
    report.check("player who cannot afford the ante sits out", broke.folded or broke.lastAction == "sits out" or broke not in game.getActivePlayers())

    pot = HandPot()
    contributors = [
        TraditionalPlayer(1, "rich", credits=0, hand=TraditionalHand()),
        TraditionalPlayer(2, "mid", credits=0, hand=TraditionalHand()),
        TraditionalPlayer(3, "short", credits=0, hand=TraditionalHand()),
    ]
    contributors[0].contributed = 100
    contributors[1].contributed = 40
    contributors[2].contributed = 40
    pot.rebuildFromContributions(contributors)
    report.check("side pots form from unequal all-in contributions", len(pot.pots) >= 2, str(pot.pots))

    seed_browser_scenarios(db_path_from_env(), tokens, report)

    listing = requests.get(f"{base}/", timeout=5)
    report.check("home listing stays public and omits decks", listing.status_code == 200 and "deck" not in listing.text)

    print("\nDemo credentials (password for every account: demo-pass)")
    for username in USERS:
        print(f"  {username}")
    print("Game URLs")
    for path in (trad_url, cs_url, live_kessel_url):
        print(f"  {frontend}{path}")
    print("Seeded Traditional scenarios are the latest Traditional games on the home page: ante sit-out, side pots, and a bomb-out hand.")
    return report.ok()


def main():
    parser = argparse.ArgumentParser(description="Run the Sabacc demo against an isolated temporary database.")
    parser.add_argument("--serve", action="store_true", help="Leave the seeded demo server running for a browser walkthrough.")
    parser.add_argument("--port", type=int, default=0, help="Backend port. Defaults to a free port.")
    parser.add_argument("--frontend", default="http://localhost:5173", help="Frontend origin used in printed game URLs.")
    parser.add_argument("--db-copy", help="Copy this existing SQLite database to a temporary working file and serve that copy. The source file is never modified.")
    parser.add_argument("--no-seed", action="store_true", help="Do not create demo accounts or sample games. Use with --db-copy to test existing data.")
    args = parser.parse_args()

    live_db = SERVER_DIR / "sabacc.db"
    before = live_db.stat().st_mtime if live_db.exists() else None

    temp_dir = tempfile.mkdtemp(prefix="sabacc-demo-")
    db_path = str(Path(temp_dir) / "demo.db")
    source_copy = None
    if args.db_copy:
        source = Path(args.db_copy).expanduser().resolve()
        if not source.is_file():
            raise SystemExit(f"Database copy source not found: {source}")
        source_copy = source
        # Copy first so migration and play never write the source file.
        import shutil
        shutil.copy2(source, db_path)
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(source) + suffix)
            if sidecar.is_file():
                shutil.copy2(sidecar, db_path + suffix)
    else:
        prepare_database(db_path)
    port = args.port or free_port()
    base = f"http://127.0.0.1:{port}"
    print(f"Demo database: {db_path}")
    print(f"Demo backend: {base}")
    server_process = start_server(db_path, port)

    report = Report()
    if args.db_copy and args.no_seed:
        print("Serving a working copy of the existing database. Demo accounts were not created.")
        print(f"Source database left unchanged: {source_copy}")
        ok = True
    else:
        tokens = register_users(base, report)
        run_walkthrough(base, tokens, report, args.frontend.rstrip("/"))
        ok = True

    after = live_db.stat().st_mtime if live_db.exists() else None
    if not (args.db_copy and args.no_seed):
        report.check("live sabacc.db was not modified", before == after)
        ok = report.summary()
    elif source_copy is not None:
        print("Source database was copied, not opened for writing.")

    if args.serve:
        if args.db_copy and args.no_seed:
            print("\nServer is running against the working copy. Log in with an existing account from that database.")
        else:
            print("\nDemo server is running. Log in with the accounts above, then open the game URLs.")
        print("Press Ctrl+C to stop.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("Demo server stopped.")
    server_process.terminate()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
