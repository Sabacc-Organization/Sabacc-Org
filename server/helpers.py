from flask import redirect, render_template, request, session, jsonify
from functools import wraps
import random
from flask_socketio import emit
# import psycopg
from dataHelpers import *
import sqlite3
from werkzeug.security import check_password_hash
import yaml
from abc import ABC, abstractmethod # allows abstract classes/methods
import copy
import json
from typing import Union
from enum import Enum
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

# Get config.yml data
config = {}
with open("config.yml", "r") as f:
    config = yaml.safe_load(f)

# Connect to database
# conn = sqlite3.connect(config['DATABASE'])
# db = conn.cursor()

"""Do not change these from the names they have in the db tables. . . Would have disastrous consequences!"""
class Game_Variant(Enum):
    TRADITIONAL = "traditional"
    CORELLIAN_SPIKE = "corellian_spike"
    KESSEL = "kessel"

class Suit:
    DEFAULT = "NONE"

class Card:
    def __init__(self, val:int, suit:str):
        self.val = val
        self.suit = suit
    def __str__(self) -> str:
        return f'{addPlusBeforeNumber(self.val)} {self.suit}'
    def __eq__(self, other:object) -> bool:
        try:
            return self.val == other.val and self.suit == other.suit
        except AttributeError:
            return False
    def toDict(self) -> dict:
        return {
            'val': self.val,
            'suit': self.suit
        }
    @staticmethod
    def fromDict(card:dict) -> object:
        return Card(val=card['val'], suit=card['suit']) if card is not None else None
    
    def toDb(self):
        return json.dumps(self.toDict())
    @staticmethod
    def fromDb(card: Union[str, dict]) -> object:
        if isinstance(card, str):
            return Card.fromDict(json.loads(card))
        if isinstance(card, dict):
            return Card.fromDict(card)

class Deck:
    def __init__(self, cards:list=None):
        self.cards = cards.copy() if cards is not None else []
    def __str__(self) -> str:
        return f'[{listToStr(self.cards)}]'
    
    def toDb(self):
        return json.dumps(self.toDict())
    @staticmethod
    def fromDb(deck: Union[str, list]) -> object:
        if isinstance(deck, str):
            return Deck.fromDict(json.loads(deck))
        if isinstance(deck, list):
            return Deck.fromDict(deck)

    def toDict(self) -> list:
        return [card.toDict() for card in self.cards]
    @staticmethod
    def fromDict(dict) -> object:
        return Deck([Card.fromDict(card) for card in dict])

    def shuffle(self):
        random.shuffle(self.cards)

    # remove a number of cards from the top (end) of the deck and return them
    def draw(self, numCards=1):
        # check there are enuf cards left in deck
        if len(self.cards) < numCards:
            print(f"ERROR: trying to draw from deck but not enough cards left")
            return None

        if numCards == 1:
            return self.cards.pop()
        else:
            drawnCards = []
            for i in range(numCards):
                drawnCards.append(self.cards.pop())
            return drawnCards

class Hand:
    def __init__(self, cards=None):
        self.cards: list = cards.copy() if cards is not None else []
        self.sort()

    def __eq__(self, other:object) -> bool:
        if len(self.cards) != len(other.cards):
            return False
        for i in range(len(self.cards)):
            if self.cards[i] != other.cards[i]:
                return False
        return True

    def __str__(self) -> str:
        self.sort()
        return f'[{listToStr(self.cards)}]'
    
    @staticmethod
    def fromDb(hand: Union[str, list]) -> object:
        if isinstance(hand, str):
            return Hand.fromDict(json.loads(hand))
        if isinstance(hand, list):
            return Hand.fromDict(hand)
    def toDict(self) -> list:
        return [card.toDict() for card in self.cards]
    @staticmethod
    def fromDict(hand) -> object:
        return Hand([Card.fromDict(card) for card in hand])

    def append(self, card:Card):
        self.cards.append(card)
    def pop(self, index:int) -> object:
        return self.cards.pop(index)
    
    def getListOfVals(self) -> list:
        return [card.val for card in self.cards]
    
    def getTotal(self) -> int:
        return sum(self.getListOfVals())
    
    # sort hand by value
    def sort(self):
        if self.cards == []:
            return
        self.cards.sort(key=(lambda x: x.val))

class HandPot:
    """
    Hand pots are a list of dicts: {"credits": int, "eligiblePlayers": [player ids]}.
    The main pot is always last. Side pots are formed from unmatched all-in bets.
    """

    def __init__(self, pots: list = None):
        if pots is None:
            self.pots = [{"credits": 0, "eligiblePlayers": []}]
        else:
            self.pots = copy.deepcopy(pots)
            if len(self.pots) == 0:
                self.pots = [{"credits": 0, "eligiblePlayers": []}]

    def getTotal(self) -> int:
        return sum(int(pot.get("credits", 0)) for pot in self.pots)

    def getMainPot(self) -> dict:
        return self.pots[-1]

    def addToMainPot(self, amount: int):
        if amount:
            self.pots[-1]["credits"] += int(amount)

    def setEligiblePlayers(self, playerIds: list):
        self.pots[-1]["eligiblePlayers"] = list(playerIds)

    def removePlayerFromAll(self, playerId: int):
        for pot in self.pots:
            if playerId in pot["eligiblePlayers"]:
                pot["eligiblePlayers"].remove(playerId)

    def reset(self, eligiblePlayerIds: list = None):
        self.pots = [{"credits": 0, "eligiblePlayers": list(eligiblePlayerIds) if eligiblePlayerIds else []}]

    def rebuildFromContributions(self, players: list):
        """
        Rebuild pots from each player's contributed total for this hand.
        Folded players' chips stay in the pots as dead money.
        Main pot (lowest shared contribution, broadest eligibility) is last.
        """
        contributors = [p for p in players if getattr(p, "contributed", 0) > 0]
        if len(contributors) == 0:
            eligible = [p.id for p in players if not p.folded]
            self.reset(eligible)
            return

        levels = sorted(set(p.contributed for p in contributors))
        newPots = []
        previousLevel = 0
        for level in levels:
            layerPlayers = [p for p in contributors if p.contributed > previousLevel]
            credits = (level - previousLevel) * len(layerPlayers)
            eligible = [p.id for p in layerPlayers if (not p.folded) and p.contributed >= level]
            if credits > 0:
                newPots.append({"credits": credits, "eligiblePlayers": eligible})
            previousLevel = level

        # Main pot last, as specified: evaluate from the end of the list.
        newPots.reverse()
        merged = []
        for pot in newPots:
            if merged and merged[-1]["eligiblePlayers"] == pot["eligiblePlayers"]:
                merged[-1]["credits"] += pot["credits"]
            else:
                merged.append(pot)
        self.pots = merged if merged else [{"credits": 0, "eligiblePlayers": [p.id for p in players if not p.folded]}]

    def toDict(self) -> list:
        return copy.deepcopy(self.pots)

    def toDb(self) -> str:
        return json.dumps(self.pots)

    @staticmethod
    def fromDict(data) -> 'HandPot':
        if isinstance(data, HandPot):
            return HandPot(data.pots)
        if isinstance(data, list):
            return HandPot(data)
        if isinstance(data, dict) and "credits" in data:
            return HandPot([data])
        return HandPot.fromDb(data)

    @staticmethod
    def fromDb(data) -> 'HandPot':
        if isinstance(data, HandPot):
            return HandPot(data.pots)
        if isinstance(data, str):
            try:
                parsed = json.loads(data)
            except json.JSONDecodeError:
                if data.isdigit():
                    pot = HandPot()
                    pot.pots[0]["credits"] = int(data)
                    return pot
                return HandPot()
            return HandPot.fromDict(parsed)
        if isinstance(data, list):
            return HandPot(data)
        if isinstance(data, int):
            pot = HandPot()
            pot.pots[0]["credits"] = data
            return pot
        return HandPot()


class Player:
    def __init__(self, id:int, username:str, credits:int, bet:int, hand:object, folded:bool, lastAction:str, contributed:int=0):
        self.id = id
        self.username = username
        if type(credits) == int:
            self.credits = credits
        else:
            print(f"ERROR: type of credits is {type(credits)}, not int")
        if type(bet) == int or bet == None:
            self.bet = bet
        else:
            print(f"ERROR: bet is not int or none, it's {type(bet)}")
        self.hand = copy.deepcopy(hand)
        self.folded = folded
        self.lastAction = lastAction
        self.contributed = contributed if contributed is not None else 0

    @abstractmethod
    def getVariant(self) -> Game_Variant:
        pass
        
    def addToHand(self, cards):
        if not isinstance(cards, list):
            cards = [cards]
        self.hand.cards.extend(cards)

    def discard(self, discardCardIndex:int):
        try:
            return self.hand.pop(discardCardIndex)
        except IndexError:
            print("ERROR: invalid index for discard card")
    
    def getIndexOfCard(self, targetCard:Card) -> int:
        for i in range(len(self.hand)):
            if self.hand[i] == targetCard:
                return i
        return -1
    
    def getBet(self) -> int:
        return self.bet if self.bet != None else 0
        
    def fold(self, pokerStyle=False):
        if not pokerStyle:
            self.credits += self.getBet()
        self.bet = None
        self.folded = True
        self.lastAction = "folded"
    
    def makeBet(self, creditAmount: int, absolute: bool = True):
        previousBet = self.getBet()
        if absolute:
            additional = creditAmount - self.getBet()
            if additional > self.credits:
                additional = max(self.credits, 0)
                creditAmount = self.getBet() + additional
            self.credits -= additional
            self.bet = creditAmount
        else:
            self.bet = self.bet if creditAmount == 0 else self.getBet()
            self.credits -= creditAmount
            if not self.bet:
                self.bet = 0
            self.bet += creditAmount

        added = self.getBet() - previousBet
        if added > 0:
            self.contributed += added

        if creditAmount != 0:
            self.lastAction = f'bets {creditAmount}'
        else:
            self.lastAction = f'checks'

class Game:
    def __init__(self,
        players:list,
        id:int=None,
        player_turn:int=None,
        p_act='',
        deck:Deck=None,
        phase='betting',
        cycle_count=0,
        completed=False,
        shift=False,
        settings={
            "PokerStyleBetting": False,
            "SmallBlind": 1,
            "BigBlind": 2
        }, created_at = None,
        move_history = None):


        self.players = players
        self.id = id
        self.player_turn = player_turn
        self.p_act = p_act
        self.deck = deck
        self.phase = phase
        self.cycle_count = cycle_count
        self.completed = completed
        self.shift = shift
        self.settings = settings
        self.created_at = created_at
        self.move_history = move_history

    @staticmethod
    @abstractmethod
    def newGame(playerIds:list, playerUsernames:list, startingCredits=1000, db=None):
        pass
    
    @abstractmethod
    def getVariant() -> Game_Variant:
        pass

    def getClientData(self, user_id = None, username = None):
        player: Player = self.getPlayer(username, user_id)
        pid = 0
        if player is None:
            pid = -1
        else:
            pid = player.id

        gameDict = self.toDict(noMutableReferences=True)
        gameDict.pop('deck')
        if self.completed is False:
            for p in range(len(gameDict['players'])):
                if gameDict["players"][p]['id'] == pid:
                    continue

                for card in gameDict["players"][p]['hand']:
                    if (self.getVariant() == Game_Variant.TRADITIONAL and card["prot"] is True):
                        continue
                    card['suit'] = 'hidden'
                    card['val'] = 0

            followGameDict = self.toDict()

            if gameDict["move_history"] is not None:
                for i in range(len(gameDict["move_history"]))[::-1]: # iterate backwards through history
                    for key, value in gameDict["move_history"][i].items():
                        followGameDict[key] = value
                    if followGameDict["completed"] is True:
                        gameDict["move_history"][i]["players"] = followGameDict["players"]
                        if player is not None:
                            gameDict["move_history"][i]["deck"] = followGameDict["deck"]
                        break

                    if "players" in gameDict["move_history"][i]:
                        for p in range(len(gameDict["move_history"][i]['players'])):
                            if gameDict["move_history"][i]["players"][p]['id'] == pid:
                                continue

                            for card in gameDict["move_history"][i]["players"][p]['hand']:
                                if (self.getVariant() == Game_Variant.TRADITIONAL and card["prot"] is True):
                                    continue
                                card['suit'] = 'hidden'
                                card['val'] = 0

                    if "deck" in gameDict["move_history"][i]:
                        gameDict["move_history"][i].pop("deck")

        users = [i.username for i in self.getActivePlayers()]

        if player is None:
            gameDict.pop("deck", None)
            if gameDict.get("move_history"):
                for move in gameDict["move_history"]:
                    move.pop("deck", None)
            return {"message": "Spectating", "gata": gameDict, "users": users, "user_id": -1, "username": ""}

        return {"message": "Good luck!", "gata": gameDict, "users": users, "user_id": int(player.id), "username": player.username}
    
    # sets up for next round
    def nextRound(self, rotateDealer=True):
        if rotateDealer:
            # rotate dealer (1st in list is always dealer) - move 1st player to end
            self.players.append(self.players.pop(0))

        anteDue = self.settings["HandPotAnte"] + self.settings["SabaccPotAnte"]
        for player in self.players:
            player.bet = None # reset bets
            player.folded = False # reset folded
            player.lastAction = '' # reset last action
            player.contributed = 0
            if player.credits < anteDue:
                # Cannot cover the full ante: sit out instead of posting a partial ante.
                player.folded = True
                player.lastAction = "sits out"
                if hasattr(player, "hand") and hasattr(player.hand, "cards"):
                    player.hand.cards = []
                continue
            player.credits -= anteDue
            player.contributed = self.settings["HandPotAnte"]

        if len(self.getActivePlayers()) <= 1:
            self.completed = True
            self.p_act = "Not enough players could afford the ante"
            return

        # Post antes into the pots immediately so credits and pots stay in sync.
        activePlayers = self.getActivePlayers()
        self.hand_pot = HandPot()
        self.hand_pot.reset([p.id for p in activePlayers])
        self.hand_pot.addToMainPot(sum(p.contributed for p in activePlayers))
        self.sabacc_pot += self.settings["SabaccPotAnte"] * len(activePlayers)

        # Variant specific stuff
        if self.getVariant() == Game_Variant.TRADITIONAL:
            self.startFirstBettingPhase()
            self.deck = TraditionalDeck()
            self.phase = "betting"
        elif self.getVariant() == Game_Variant.CORELLIAN_SPIKE:
            self.deck = CorellianSpikeDeck()
            self.discardPile = [self.drawFromDeck()]
            self.phase = "card"
            self.player_turn = activePlayers[0].id

        if self.completed:
            return

        self.shuffleDeck()
        self.dealHands()

        self.cycle_count = 0
        self.p_act = ""
        self.completed = False

    def dealHands(self):
        for player in self.players:
            if player.folded:
                player.hand.cards = []
            else:
                player.hand.cards = [self.drawFromDeck(), self.drawFromDeck()]

    def ensureHandPot(self):
        if not isinstance(self.hand_pot, HandPot):
            self.hand_pot = HandPot.fromDb(self.hand_pot)
        return self.hand_pot

    def handPotForDb(self):
        return self.ensureHandPot().toDb()

    def startFirstBettingPhase(self): # blinds and antes
        # Antes are posted in nextRound so Corellian Spike card costs are not wiped
        # when the first betting phase begins. Keep a fallback for older callers.
        activePlayers = self.getActivePlayers()
        self.ensureHandPot()
        if self.hand_pot.getTotal() == 0:
            self.hand_pot.reset([p.id for p in activePlayers])
            self.hand_pot.addToMainPot(self.settings["HandPotAnte"] * len(activePlayers))
            self.sabacc_pot += self.settings["SabaccPotAnte"] * len(activePlayers)

        # Player turn (not PokerStyleBetting)
        self.player_turn = activePlayers[0].id if activePlayers else None

        # Blinds
        if self.settings["PokerStyleBetting"]:
            smallBlind = activePlayers[1 % len(activePlayers)]
            smallBlindAmount = min(self.settings["SmallBlind"], smallBlind.credits)
            smallBlind.bet = smallBlindAmount
            smallBlind.credits -= smallBlindAmount
            smallBlind.contributed += smallBlindAmount

            bigBlind = activePlayers[2 % len(activePlayers)]
            bigBlindAmount = min(self.settings["BigBlind"], bigBlind.credits)
            bigBlind.bet = bigBlindAmount
            bigBlind.credits -= bigBlindAmount
            bigBlind.contributed += bigBlindAmount

            self.player_turn = activePlayers[3 % len(activePlayers)].id
    
    def getGameData(self):

        gameDict = self.toDict()
        if self.getVariant() != Game_Variant.KESSEL:
            gameDict.pop('deck')
        users = [i.username for i in self.getActivePlayers()]

        return {"message": "Good luck!", "gata": gameDict, "users": users}

    # shuffle deck
    def shuffleDeck(self):
        self.deck.shuffle()

    def drawFromDeck(self):
        # if deck is empty, reshuffle
        if len(self.deck.cards) == 0:
            self._reshuffle()
        return self.deck.draw()
    
    @abstractmethod
    def _reshuffle(self):
        pass

    # roll shift
    def rollShift(self):
        roll1 = random.randint(1, 6)
        roll2 = random.randint(1, 6)
        self.shift = roll1 == roll2
        return self.shift
        
    def getActivePlayers(self):
        activePlayers = []
        for player in self.players:
            if not player.folded:
                activePlayers.append(player)
        return activePlayers
    
    def getPreviousPlayer(self, player):
        for player in (self.players[:self.players.index(player)] + self.players[self.players.index(player) + 1:]).reversed():
            if not player.folded:
                return player
    
    def getNextPlayerInPhase(self, player):

        simpleNextPlayer = None
        players = self.getActivePlayers()

        if players.index(player) < len(players) - 1:
            simpleNextPlayer = players[players.index(player) + 1]

        if self.phase == "betting":
            nextPlayer = None
            if not self.settings["PokerStyleBetting"]:
                betAmount = [i.getBet() for i in self.players]
                betAmount.append(0)
                betAmount = max(betAmount)
                for i in players:
                    iBet = i.bet if i.bet != None else -1
                    if iBet < betAmount:
                        nextPlayer = i
                        break
            elif self.settings["PokerStyleBetting"]:
                if simpleNextPlayer == None:
                    simpleNextPlayer = players[0]
                startIdx = players.index(simpleNextPlayer)
                candidate = None
                for offset in range(len(players)):
                    current = players[(startIdx + offset) % len(players)]
                    if current.credits > 0:
                        candidate = current
                        break
                if candidate is not None and (candidate.bet == None or candidate.getBet() < self.getGreatestBet()):
                    nextPlayer = candidate

            return nextPlayer
        else:
            return simpleNextPlayer
        
    @abstractmethod
    def getNextPhase(self):
        """
        This method should return the next phase of the game based on the current state.

        Returns:
            str: The next phase of the game.
        """
        pass

    def getPlayerDex(self, username:str=None, id:int=None):
        for i in range(len(self.players)):
            player = self.players[i]
            if player.username == username or player.id == id:
                return i
        return -1
    def getPlayer(self, username:str=None, id:int=None):
        dex = self.getPlayerDex(username=username, id=id)
        return None if dex == -1 else self.players[dex]
    def containsPlayer(self, username:str=None, id:int=None) -> bool:
        return self.getPlayer(username=username, id=id) != None
    
    def getGreatestBet(self):
        maxBet = 0
        for player in self.getActivePlayers():
            if player.getBet() > maxBet:
                maxBet = player.getBet()
        return maxBet
    
    def deckToDb(self):
        return self.deck.toDb()
    
    def moveHistoryToDb(self):
        return json.dumps(self.move_history)
    
    def settingsToDb(self):
        return json.dumps(self.settings)
    
    # compare games to see what has changed
    def compare(self, other):
        selfDict = self.toDict()
        originalValues = {}
        for key, value, in other.toDict().items():
            if value != selfDict[key]:
                originalValues[key] = value
        return originalValues
    
    @abstractmethod
    def toDict(self, noMutableReferences: bool = False):
        pass
    def quitFromCompletedGame(self, player, db, modifyDb=True):
        if self.completed == False:
            return
        
        player.lastAction = "quit the game"
        self.players.remove(player)
        if self.player_turn == player.id:
            if len(self.getActivePlayers()) > 0:
                self.player_turn = self.getActivePlayers()[0].id
            else:
                self.player_turn = None
        self.p_act = player.username + " quit the game"

        if modifyDb:
            dbList = [
                self.playersToDb(),
                self.player_turn,
                self.p_act,
                self.id
            ]

            db.execute(f"UPDATE {self.getVariant().value}_games SET players = ?, player_turn = ?, p_act = ? WHERE game_id = ?", dbList)

    def betPhaseAction(self, params:dict, player, db, modifyDb=True):
        self.ensureHandPot()
        players = self.getActivePlayers()

        if params["action"] == "check":
            if player.getBet() != self.getGreatestBet():
                return
            player.makeBet(0, False)

        elif params["action"] == "bet":
            if player.getBet() != self.getGreatestBet() or player.bet != None or players.index(player) != 0:
                return
            amount = parseCreditAmount(params.get("amount"))
            if amount is None:
                return
            maxBet = player.getBet() + player.credits
            if amount > maxBet:
                amount = maxBet
            player.makeBet(amount, True)

        elif params["action"] == 'call':
            callAmount = min(self.getGreatestBet(), player.getBet() + player.credits)
            player.makeBet(callAmount, True)
            player.lastAction = 'calls' if callAmount >= self.getGreatestBet() else f'goes all in ({callAmount})'

        elif params["action"] == 'allIn':
            allInTotal = player.getBet() + max(player.credits, 0)
            player.makeBet(allInTotal, True)
            player.lastAction = f'goes all in ({allInTotal})'

        elif params["action"] == 'raise':
            amount = parseCreditAmount(params.get("amount"))
            if amount is None:
                return
            maxBet = player.getBet() + player.credits
            if amount > maxBet:
                amount = maxBet
            if amount <= self.getGreatestBet():
                return
            player.makeBet(amount, True)
            player.lastAction = f'raises to {amount}'

        nextPlayer = self.getNextPlayerInPhase(player)

        if params['action'] == "fold":
            player.fold(self.settings["PokerStyleBetting"])
            self.hand_pot.removePlayerFromAll(player.id)

        elif params["action"] == "quit":
            player.lastAction = "quit the game"
            self.hand_pot.removePlayerFromAll(player.id)
            self.players.remove(player)
            if nextPlayer != None:
                if nextPlayer.getBet() == self.getGreatestBet():
                    nextPlayer = None

        players = self.getActivePlayers()

        if len(players) == 1:
            winningPlayer = players[0]
            self.collectBetsIntoPots()
            winningPlayer.credits += self.hand_pot.getTotal()
            self.hand_pot.reset()
            winningPlayer.bet = None

        if nextPlayer == None and len(players) > 1:
            self.collectBetsIntoPots()

        # Update game object before db update
        self.phase = 'betting' if nextPlayer != None else self.getNextPhase()
        self.player_turn = nextPlayer.id if nextPlayer != None else (players[0].id if len(players) > 0 else None)
        self.p_act = player.username + " " + player.lastAction
        self.completed = len(players) <= 1

        if modifyDb:
            dbList = [
                self.playersToDb(),
                self.handPotForDb(),
                self.phase,
                self.player_turn,
                self.p_act,
                self.completed,
                self.id
            ]
        
            db.execute(f"UPDATE {self.getVariant().value}_games SET players = ?, hand_pot = ?, phase = ?, player_turn = ?, p_act = ?, completed = ? WHERE game_id = ?", dbList)

    def collectBetsIntoPots(self):
        """Move current bets into the hand-pot structure, forming side pots when needed."""
        self.ensureHandPot()
        currentBets = sum(player.getBet() for player in self.players)
        contributedTotal = sum(getattr(player, "contributed", 0) for player in self.players)
        extraCredits = self.hand_pot.getTotal() - (contributedTotal - currentBets)
        if extraCredits < 0:
            extraCredits = 0
        for player in self.players:
            player.bet = None
        self.returnUncalledBets()
        self.hand_pot.rebuildFromContributions(self.players)
        if extraCredits:
            self.hand_pot.addToMainPot(extraCredits)

    def returnUncalledBets(self):
        """Return any contribution no other player matched, as in Texas Hold'em."""
        ranked = sorted(self.players, key=lambda p: getattr(p, "contributed", 0), reverse=True)
        if len(ranked) == 0:
            return
        highest = getattr(ranked[0], "contributed", 0)
        second = getattr(ranked[1], "contributed", 0) if len(ranked) > 1 else 0
        if highest <= second:
            return
        leaders = [p for p in ranked if getattr(p, "contributed", 0) == highest]
        if len(leaders) != 1:
            return
        refund = highest - second
        leaders[0].credits += refund
        leaders[0].contributed -= refund
        leaders[0].lastAction = f"uncalled bet of {refund} returned"
    
    def shiftPhaseAction(self, params:dict, player, db, modifyDb=True):
        if params["action"] == "shift":
            self._shift = self.rollShift()

            if self._shift:
                self.doShift()

            # Set the Shift message
            shiftStr = "Sabacc shift!" if self._shift else "No shift!"

            # Update game object before db update

            self.phase = self.getNextPhase()
            self.p_act = shiftStr
            self.cycle_count += 1
        elif params["action"] == "quit":
            self.ensureHandPot()
            self.hand_pot.removePlayerFromAll(player.id)
            self.players.remove(player)
            self.p_act = player.username + " quit the game"
            if len(self.getActivePlayers()) == 1:
                winningPlayer = self.getActivePlayers()[0]
                winningPlayer.credits += self.hand_pot.getTotal() + winningPlayer.getBet()
                self.hand_pot.reset()
                winningPlayer.bet = None
                self.p_act += "; " + winningPlayer.username + " wins!"
                self.completed = True

        self.player_turn = self.getActivePlayers()[0].id

        if modifyDb:
            dbList = [
                self.phase,
                self.handPotForDb(),
                self.deck.toDb(),
                self.playersToDb(),
                self.cycle_count,
                self.player_turn,
                self._shift,
                self.p_act,
                self.completed,
                self.id
            ]

            db.execute(f"UPDATE {self.getVariant().value}_games SET phase = ?, hand_pot = ?, deck = ?, players = ?, cycle_count = ?, player_turn = ?, shift = ?, p_act = ?, completed = ? WHERE game_id = ?", dbList)

    def evaluatePotWinner(self, eligiblePlayers: list, potCredits: int):
        raise NotImplementedError("evaluatePotWinner is only used by traditional and Corellian Spike")

    def evaluatePotWinners(self, eligiblePlayers: list, potCredits: int):
        winner, bestHand, actionStr = self.evaluatePotWinner(eligiblePlayers, potCredits)
        return ([winner] if winner is not None else []), bestHand, actionStr

    def isSabaccHand(self, bestHand) -> bool:
        return False

    def playerHasSabaccHand(self, player) -> bool:
        return False

    def awardSplitPot(self, credits: int, winners: list):
        """Split a pot evenly. Odd credits go to tied winners starting left of the dealer."""
        if not winners or credits <= 0:
            return
        share = credits // len(winners)
        odd = credits % len(winners)
        ordered = []
        if self.players:
            seatOrder = self.players[1:] + self.players[:1]
            ordered = [p for p in seatOrder if p in winners]
        for winner in winners:
            if winner not in ordered:
                ordered.append(winner)
        for index, winner in enumerate(ordered):
            winner.credits += share + (1 if index < odd else 0)

    def evaluatePots(self) -> dict:
        """
        Evaluate pots from the end of the list to the start.
        Each pot is awarded to the best eligible hand. Side-pot credits are not
        stranded if the overall best hand belongs to a short stack.
        """
        self.ensureHandPot()
        results = []
        mainWinner = None
        mainBestHand = None
        mainWinners = []
        pActParts = []
        numPots = len(self.hand_pot.pots)

        for i in range(len(self.hand_pot.pots) - 1, -1, -1):
            pot = self.hand_pot.pots[i]
            isMainPot = (i == len(self.hand_pot.pots) - 1)
            potLabel = "main pot" if isMainPot else f"side pot {numPots - 1 - i}"
            eligiblePlayers = [p for p in self.players if p.id in pot["eligiblePlayers"] and not p.folded]

            if len(eligiblePlayers) == 0:
                if pot["credits"] > 0:
                    self.sabacc_pot += pot["credits"]
                    pActParts.append(f"{pot['credits']} credits from {potLabel} unclaimed and moved to the sabacc pot")
                results.append({"credits": pot["credits"], "winner": None})
                continue

            if len(eligiblePlayers) == 1:
                winners = [eligiblePlayers[0]]
                bestHand = None
                actionStr = ""
            else:
                winners, bestHand, actionStr = self.evaluatePotWinners(eligiblePlayers, pot["credits"])

            if actionStr:
                pActParts.append(actionStr)

            if isMainPot:
                mainWinner = winners[0] if winners else None
                mainBestHand = bestHand
                mainWinners = winners

            if winners:
                self.awardSplitPot(pot["credits"], winners)
                results.append({"credits": pot["credits"], "winner": winners[0], "winners": winners})
                if len(winners) == 1:
                    pActParts.append(f"{winners[0].username} wins {pot['credits']} credits from {potLabel}")
                else:
                    names = ", ".join(w.username for w in winners)
                    pActParts.append(f"{names} split {pot['credits']} credits from {potLabel}")
            else:
                results.append({"credits": pot["credits"], "winner": None, "winners": []})

        self.hand_pot.reset()

        sabaccWinners = []
        if mainWinners:
            for winner in mainWinners:
                if mainBestHand is not None and self.isSabaccHand(mainBestHand):
                    sabaccWinners.append(winner)
                elif self.playerHasSabaccHand(winner):
                    sabaccWinners.append(winner)
        if sabaccWinners and self.sabacc_pot > 0:
            potAmount = self.sabacc_pot
            self.awardSplitPot(potAmount, sabaccWinners)
            if len(sabaccWinners) == 1:
                pActParts.append(f"{sabaccWinners[0].username} wins {potAmount} credits from sabacc pot")
            else:
                names = ", ".join(w.username for w in sabaccWinners)
                pActParts.append(f"{names} split {potAmount} credits from sabacc pot")
            self.sabacc_pot = 0

        self.p_act = "; ".join(pActParts) if pActParts else "No winners"
        return {
            "mainWinner": mainWinner,
            "mainBestHand": mainBestHand,
            "results": results
        }

    # abstract method for card actions (draw, trade, etc.)
    # each sub game class must override
    @abstractmethod
    def action(self, action, actionParams):
        pass

""" These must be imported after all the parent classes are defined """
from traditional.traditionalHelpers import *
from corellian_spike.corellianHelpers import *
from kessel.kesselHelpers import *

# For getting a list of dictionaries for rows in a database.
def getDictsForDB(cursor: sqlite3.Cursor):
    rows = cursor.fetchall()
    columns = cursor.description

    returnList = []
    for row in rows:
        rowDict = {}
        for i, col in enumerate(columns):
            rowDict[col[0]] = row[i]
        returnList.append(rowDict)
    
    return returnList

# Deprecated function for returning error pages to users
def apology(message, code=400):
    """Render message as an apology to user."""
    def escape(s):
        """
        Escape special characters.

        https://github.com/jacebrowning/memegen#special-characters
        """
        for old, new in [("-", "--"), (" ", "-"), ("_", "__"), ("?", "~q"),
                         ("%", "~p"), ("#", "~h"), ("/", "~s"), ("\"", "''")]:
            s = s.replace(old, new)
        return s
    return render_template("apology.html", top=code, bottom=escape(message)), code

# Deprecated decorated function for requiring users to login on certain pages
def login_required(f):
    """
    Decorate routes to require login.

    https://flask.palletsprojects.com/en/1.1.x/patterns/viewdecorators/
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated_function

SESSION_TTL = timedelta(days=30)


def parseCreditAmount(value):
    """Accept only whole non-negative credit amounts."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float):
        if value != value or value < 0 or int(value) != value:
            return None
        return int(value)
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def hashSessionToken(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def createSession(conn: sqlite3.Connection, username: str) -> str:
    token = secrets.token_urlsafe(32)
    expiresAt = (datetime.now(timezone.utc) + SESSION_TTL).isoformat()
    db = conn.cursor()
    db.execute(
        "INSERT INTO sessions (token_hash, username, expires_at) VALUES (?, ?, ?)",
        [hashSessionToken(token), username, expiresAt],
    )
    conn.commit()
    return token


def deleteSession(conn: sqlite3.Connection, token: str):
    if not token:
        return
    db = conn.cursor()
    db.execute("DELETE FROM sessions WHERE token_hash = ?", [hashSessionToken(token)])
    conn.commit()


def checkSession(conn: sqlite3.Connection, username, token):
    if not token:
        return {"message": "Must provide session token", "status": 401}

    db = conn.cursor()
    db.execute(
        "SELECT username, expires_at FROM sessions WHERE token_hash = ?",
        [hashSessionToken(token)],
    )
    rows = getDictsForDB(db)
    if not rows:
        return {"message": "Invalid session", "status": 401}

    sessionUsername = rows[0]["username"]
    expiresAt = rows[0]["expires_at"]
    try:
        expiry = datetime.fromisoformat(expiresAt)
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        deleteSession(conn, token)
        return {"message": "Invalid session", "status": 401}

    if expiry < datetime.now(timezone.utc):
        deleteSession(conn, token)
        return {"message": "Session expired", "status": 401}

    if username and username != sessionUsername:
        return {"message": "Session does not match username", "status": 401}

    return {"message": "Logged in!", "status": 200, "username": sessionUsername}


def authenticateRequest(conn: sqlite3.Connection, payload):
    """Authenticate with a session token when present, otherwise a password."""
    if payload is None:
        return {"message": "Must provide login data", "status": 401}

    username = payload.get("username")
    token = payload.get("token")
    password = payload.get("password")

    if token:
        return checkSession(conn, username, token)
    return checkLogin(conn, username, password)


# Attempt to Authenticate User
def checkLogin(conn: sqlite3.Connection, username, password):
    db = conn.cursor()
    # If username is none
    if not username:
        return {"message": "Must provide username", "status": 401}

    # If password is none
    if not password:
        return {"message": "Must provide password", "status": 401}

    # Attempt to find the password hash of this user
    orHash = None
    try:
        db.execute("SELECT * FROM users WHERE username = ?", [username])
        orHash = getDictsForDB(db)[0]["hash"]
    except IndexError:
        # If user does not exist
        return {"message": f"User {username} does not exist", "status": 401}

    if check_password_hash(orHash, password) == False:
        return {"message": f"Incorrect password", "status": 401}

    # User authenticated!
    return {"message": "Logged in!", "status": 200}