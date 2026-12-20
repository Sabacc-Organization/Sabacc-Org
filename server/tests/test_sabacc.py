"""Automated checks for auth, listings, and the three Sabacc variants."""

import json
import os
import sqlite3
import sys
import unittest

SERVER_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if SERVER_DIR not in sys.path:
    sys.path.insert(0, SERVER_DIR)

import helpers
from helpers import HandPot, parseCreditAmount
from traditional.traditionalHelpers import TraditionalGame, TraditionalPlayer, TraditionalHand, TraditionalCard
from corellian_spike.corellianHelpers import CorellianSpikeGame, CorellianSpikePlayer
from kessel.kesselHelpers import KesselGame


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


class DummyDB:
    def execute(self, *args, **kwargs):
        return None


def make_traditional(credits):
    players = [
        TraditionalPlayer(index + 1, name, credits=amount, hand=TraditionalHand())
        for index, (name, amount) in enumerate(credits)
    ]
    game = TraditionalGame(players=players, settings=TRAD_SETTINGS)
    game.nextRound(rotateDealer=False)
    return game


def act(game, username, action, amount=None):
    player = game.getPlayer(username=username)
    params = {"action": action, "username": username}
    if amount is not None:
        params["amount"] = amount
    game.betPhaseAction(params, player, db=None, modifyDb=False)


class CreditParsingTests(unittest.TestCase):
    def test_rejects_invalid_bets(self):
        self.assertIsNone(parseCreditAmount(-1))
        self.assertIsNone(parseCreditAmount(1.5))
        self.assertIsNone(parseCreditAmount(float("nan")))
        self.assertIsNone(parseCreditAmount(True))
        self.assertEqual(parseCreditAmount(10), 10)
        self.assertEqual(parseCreditAmount("7"), 7)


class SidePotTests(unittest.TestCase):
    def test_uncalled_bet_is_returned(self):
        game = make_traditional([("a", 200), ("b", 200), ("c", 200)])
        game.getPlayer(username="a").contributed = 50
        game.getPlayer(username="b").contributed = 20
        game.getPlayer(username="c").contributed = 20
        game.getPlayer(username="a").credits = 150
        game.returnUncalledBets()
        self.assertEqual(game.getPlayer(username="a").credits, 180)
        self.assertEqual(game.getPlayer(username="a").contributed, 20)

    def test_multiple_all_ins_create_side_pot(self):
        game = make_traditional([("a", 40), ("b", 80), ("c", 200)])
        for _ in range(20):
            if game.phase != "betting":
                break
            player = game.getPlayer(id=game.player_turn)
            if player.username in ("a", "b") and player.credits > 0:
                act(game, player.username, "allIn")
            elif player.getBet() < game.getGreatestBet():
                act(game, player.username, "call")
            else:
                act(game, player.username, "check")
        self.assertGreaterEqual(len(game.hand_pot.pots), 2)
        self.assertIn(1, game.hand_pot.pots[-1]["eligiblePlayers"])
        self.assertNotIn(1, game.hand_pot.pots[0]["eligiblePlayers"])

    def test_tied_pot_splits_odd_credit_left_of_dealer(self):
        game = make_traditional([("a", 200), ("b", 200), ("c", 200)])
        for player in game.players:
            player.credits = 0
        game.awardSplitPot(5, [game.players[0], game.players[1]])
        self.assertEqual(game.players[1].credits, 3)
        self.assertEqual(game.players[0].credits, 2)

    def test_ante_sit_out(self):
        game = make_traditional([("a", 100), ("b", 10), ("c", 100)])
        sitout = game.getPlayer(username="b")
        self.assertTrue(sitout.folded)
        self.assertEqual(sitout.lastAction, "sits out")
        self.assertEqual(sitout.credits, 10)
        self.assertNotIn(sitout.id, game.hand_pot.pots[-1]["eligiblePlayers"])

    def test_bomb_out_uses_relevant_pots(self):
        game = make_traditional([("a", 40), ("b", 200), ("c", 200)])
        for _ in range(20):
            if game.phase != "betting":
                break
            player = game.getPlayer(id=game.player_turn)
            if player.username == "a" and player.credits > 0:
                act(game, player.username, "allIn")
            elif player.username == "b" and game.getGreatestBet() < 40:
                act(game, player.username, "raise", 40)
            elif player.getBet() < game.getGreatestBet():
                act(game, player.username, "call")
            else:
                act(game, player.username, "check")
        short = game.getPlayer(username="a")
        relevant = 0
        for pot in game.hand_pot.pots:
            if short.id in pot["eligiblePlayers"]:
                relevant += int(round(pot["credits"] * 0.1))
        whole = int(round(game.hand_pot.getTotal() * 0.1))
        self.assertGreater(relevant, 0)
        self.assertLess(relevant, whole)


class CorellianSpikeTests(unittest.TestCase):
    def test_antes_enter_pots_at_round_start(self):
        players = [
            CorellianSpikePlayer(1, "a", credits=100),
            CorellianSpikePlayer(2, "b", credits=100),
        ]
        game = CorellianSpikeGame(players=players, settings=CS_SETTINGS)
        game.nextRound(rotateDealer=False)
        self.assertEqual(game.players[0].credits, 85)
        self.assertEqual(game.hand_pot.getTotal(), 10)
        self.assertEqual(game.sabacc_pot, 20)

    def test_first_round_draw_cost_survives_betting_start(self):
        players = [
            CorellianSpikePlayer(1, "a", credits=100),
            CorellianSpikePlayer(2, "b", credits=100),
        ]
        game = CorellianSpikeGame(players=players, settings=CS_SETTINGS)
        game.nextRound(rotateDealer=False)
        drawer = game.getPlayer(id=game.player_turn)
        game.action({"username": drawer.username, "action": "deckDraw"}, DummyDB())
        self.assertEqual(game.hand_pot.getTotal(), 15)
        other = game.getPlayer(id=game.player_turn)
        game.action({"username": other.username, "action": "stand"}, DummyDB())
        self.assertEqual(game.phase, "betting")
        self.assertEqual(game.hand_pot.getTotal(), 15)
        self.assertEqual(game.sabacc_pot, 20)

    def test_discard_requires_a_chosen_card(self):
        players = [
            CorellianSpikePlayer(1, "a", credits=100),
            CorellianSpikePlayer(2, "b", credits=100),
        ]
        game = CorellianSpikeGame(players=players, settings=CS_SETTINGS)
        game.nextRound(rotateDealer=False)
        player = game.getPlayer(id=game.player_turn)
        player.hand.cards.append(game.drawFromDeck())
        result = game.action({"username": player.username, "action": "discard", "trade": {}}, DummyDB())
        self.assertEqual(result, "Choose a card to discard")
        self.assertEqual(len(player.hand.cards), 3)

    def test_cannot_discard_with_two_cards(self):
        players = [
            CorellianSpikePlayer(1, "a", credits=100),
            CorellianSpikePlayer(2, "b", credits=100),
        ]
        game = CorellianSpikeGame(players=players, settings=CS_SETTINGS)
        game.nextRound(rotateDealer=False)
        player = game.getPlayer(id=game.player_turn)
        self.assertEqual(len(player.hand.cards), 2)
        result = game.action({
            "username": player.username,
            "action": "discard",
            "trade": player.hand.cards[0].toDict(),
        }, DummyDB())
        self.assertEqual(result, "You must keep at least two cards")
        self.assertEqual(len(player.hand.cards), 2)

    def test_action_cannot_drive_credits_negative(self):
        players = [
            CorellianSpikePlayer(1, "a", credits=100),
            CorellianSpikePlayer(2, "b", credits=100),
        ]
        game = CorellianSpikeGame(players=players, settings=CS_SETTINGS)
        game.nextRound(rotateDealer=False)
        player = game.getPlayer(id=game.player_turn)
        player.credits = 2
        result = game.action({"username": player.username, "action": "deckDraw"}, DummyDB())
        self.assertEqual(result, "Not enough credits to draw")
        self.assertEqual(player.credits, 2)


class KesselTests(unittest.TestCase):
    def test_quit_advances_turn_and_can_end_game(self):
        game = KesselGame.newGame([1, 2, 3], ["a", "b", "c"], settings={"startingChips": 8, "playersChooseShiftTokens": False})
        quitter = game.getPlayer(id=game.player_turn)
        game.quitPlayer(quitter, DummyDB())
        self.assertTrue(quitter.outOfGame)
        self.assertIn("quit the game", game.p_act)
        self.assertNotEqual(game.player_turn, quitter.id)
        while len(game.getActivePlayers()) > 1:
            game.quitPlayer(game.getActivePlayers()[0], DummyDB())
        self.assertTrue(game.completed)

    def test_empty_discard_draw_is_rejected(self):
        game = KesselGame.newGame([1, 2], ["a", "b"], settings={"startingChips": 8, "playersChooseShiftTokens": False})
        game.positiveDiscard = []
        player = game.getPlayer(id=game.player_turn)
        result = game.action({"username": player.username, "action": "positiveDiscardDraw"}, DummyDB())
        self.assertEqual(result, "positive discard pile is empty")


class MigrationTests(unittest.TestCase):
    def test_integer_hand_pot_upgrades_without_losing_credits(self):
        os.chdir(SERVER_DIR)
        import app as sabacc_app
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE traditional_games (game_id INTEGER PRIMARY KEY, players TEXT, hand_pot INTEGER)")
        conn.execute(
            "INSERT INTO traditional_games (game_id, players, hand_pot) VALUES (1, ?, 42)",
            [json.dumps([{"id": 1, "folded": False}, {"id": 2, "folded": True}])],
        )
        sabacc_app.migrateHandPotsToSidePotFormat(conn)
        stored = conn.execute("SELECT hand_pot FROM traditional_games WHERE game_id = 1").fetchone()[0]
        parsed = json.loads(stored)
        self.assertEqual(parsed[0]["credits"], 42)
        self.assertEqual(parsed[0]["eligiblePlayers"], [1])
        # Running again must leave the upgraded row unchanged.
        sabacc_app.migrateHandPotsToSidePotFormat(conn)
        again = json.loads(conn.execute("SELECT hand_pot FROM traditional_games WHERE game_id = 1").fetchone()[0])
        self.assertEqual(again, parsed)


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(SERVER_DIR)
        import app as sabacc_app
        cls.app = sabacc_app.app
        cls.client = cls.app.test_client()

    def test_login_session_and_player_listing_hides_hands(self):
        username = "tester_pass1"
        password = "secret"
        register = self.client.post("/register", json={
            "username": username,
            "password": password,
            "confirmPassword": password,
        })
        if register.status_code == 409:
            login = self.client.post("/login", json={"username": username, "password": password})
        else:
            self.assertEqual(register.status_code, 200)
            login = register
        token = login.get_json()["token"]
        session = self.client.post("/session", json={"token": token})
        self.assertEqual(session.status_code, 200)
        self.assertEqual(session.get_json()["username"], username)

        host = self.client.post("/host", json={
            "token": token,
            "players": [],
            "game_variant": "traditional",
            "settings": TRAD_SETTINGS,
        })
        # Hosting alone is rejected; create a second user if needed.
        if host.status_code != 200:
            other = "tester_pass1_b"
            created = self.client.post("/register", json={
                "username": other,
                "password": password,
                "confirmPassword": password,
            })
            self.assertIn(created.status_code, (200, 409))
            host = self.client.post("/host", json={
                "token": token,
                "players": [other],
                "game_variant": "traditional",
                "settings": TRAD_SETTINGS,
            })
        self.assertEqual(host.status_code, 200)

        listing = self.client.post("/player", json={"username": username})
        self.assertEqual(listing.status_code, 200)
        games = listing.get_json()["games"]["traditional"]
        self.assertTrue(games)
        for game in games:
            self.assertNotIn("deck", game)
            for player in game["players"]:
                self.assertNotIn("hand", player)

    def test_host_rejects_invalid_settings_and_short_username(self):
        short = self.client.post("/register", json={
            "username": "ab",
            "password": "secret",
            "confirmPassword": "secret",
        })
        self.assertEqual(short.status_code, 400)

        token_response = self.client.post("/register", json={
            "username": "settings_host",
            "password": "secret",
            "confirmPassword": "secret",
        })
        if token_response.status_code == 409:
            token_response = self.client.post("/login", json={"username": "settings_host", "password": "secret"})
        token = token_response.get_json()["token"]
        guest = self.client.post("/register", json={
            "username": "settings_guest",
            "password": "secret",
            "confirmPassword": "secret",
        })
        self.assertIn(guest.status_code, (200, 409))

        bad = self.client.post("/host", json={
            "token": token,
            "players": ["settings_guest"],
            "game_variant": "traditional",
            "settings": {**TRAD_SETTINGS, "StartingCredits": -5},
        })
        self.assertEqual(bad.status_code, 400)

        alone = self.client.post("/host", json={
            "token": token,
            "players": [],
            "game_variant": "traditional",
            "settings": TRAD_SETTINGS,
        })
        self.assertEqual(alone.status_code, 400)


class SpectatorPrivacyTests(unittest.TestCase):
    def test_spectator_sees_no_hidden_hands_or_deck(self):
        game = make_traditional([("a", 100), ("b", 100)])
        data = game.getClientData(user_id=-1, username="")
        self.assertEqual(data["message"], "Spectating")
        self.assertNotIn("deck", data["gata"])
        for player in data["gata"]["players"]:
            for card in player["hand"]:
                self.assertEqual(card["suit"], "hidden")
                self.assertEqual(card["val"], 0)

    def test_player_sees_only_their_own_hand(self):
        game = make_traditional([("a", 100), ("b", 100)])
        player = game.players[0]
        data = game.getClientData(user_id=player.id, username=player.username)
        own = next(p for p in data["gata"]["players"] if p["id"] == player.id)
        other = next(p for p in data["gata"]["players"] if p["id"] != player.id)
        self.assertNotEqual(own["hand"][0]["suit"], "hidden")
        self.assertEqual(other["hand"][0]["suit"], "hidden")
        self.assertNotIn("deck", data["gata"])

    def test_kessel_spectator_sees_no_cards_or_decks(self):
        game = KesselGame.newGame([1, 2], ["a", "b"], settings={"startingChips": 8, "playersChooseShiftTokens": False})
        data = game.getClientData(user_id=-1, username="")
        self.assertNotIn("positiveDeck", data["gata"])
        self.assertNotIn("negativeDeck", data["gata"])
        for player in data["gata"]["players"]:
            self.assertEqual(player["positiveCard"]["suit"], "hidden")
            self.assertEqual(player["negativeCard"]["suit"], "hidden")


class SocketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(SERVER_DIR)
        import app as sabacc_app
        cls.sabacc_app = sabacc_app
        cls.http = sabacc_app.app.test_client()

    def _register(self, username):
        response = self.http.post("/register", json={
            "username": username,
            "password": "secret",
            "confirmPassword": "secret",
        })
        if response.status_code == 409:
            response = self.http.post("/login", json={"username": username, "password": "secret"})
        self.assertEqual(response.status_code, 200)
        return response.get_json()["token"]

    def test_spectator_forged_username_and_action_errors(self):
        host_token = self._register("sock_host")
        other_token = self._register("sock_guest")
        host = self.http.post("/host", json={
            "token": host_token,
            "players": ["sock_guest"],
            "game_variant": "corellian_spike",
            "settings": CS_SETTINGS,
        })
        self.assertEqual(host.status_code, 200)
        game_id = host.get_json()["redirect"].rsplit("/", 1)[-1]

        spectator = self.sabacc_app.socketio.test_client(self.sabacc_app.app)
        spectator.emit("getGame", {
            "username": "sock_host",
            "game_id": game_id,
            "game_variant": "corellian_spike",
        })
        updates = [event for event in spectator.get_received() if event["name"] == "clientUpdate"]
        self.assertTrue(updates)
        payload = updates[-1]["args"][0]
        self.assertEqual(payload["message"], "Spectating")
        self.assertNotIn("deck", payload["gata"])
        for player in payload["gata"]["players"]:
            for card in player["hand"]:
                self.assertEqual(card["suit"], "hidden")

        player = self.sabacc_app.socketio.test_client(self.sabacc_app.app)
        player.emit("getGame", {
            "token": host_token,
            "username": "sock_host",
            "game_id": game_id,
            "game_variant": "corellian_spike",
        })
        player.get_received()
        player.emit("gameAction", {
            "token": host_token,
            "username": "sock_host",
            "game_id": game_id,
            "game_variant": "corellian_spike",
            "action": "discard",
            "trade": {},
        })
        errors = [event for event in player.get_received() if event["name"] == "actionError"]
        self.assertTrue(errors)
        self.assertIn("two cards", errors[-1]["args"][0]["message"])

        # A second getGame after the same client reconnects returns a fresh snapshot.
        player.emit("getGame", {
            "token": host_token,
            "username": "sock_host",
            "game_id": game_id,
            "game_variant": "corellian_spike",
        })
        again = [event for event in player.get_received() if event["name"] == "clientUpdate"]
        self.assertTrue(again)
        self.assertEqual(again[-1]["args"][0]["username"], "sock_host")


if __name__ == "__main__":
    unittest.main()
