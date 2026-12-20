import test from "node:test";
import assert from "node:assert/strict";
import {
    discardState,
    actionPriceTooltip,
    sidePotSummary,
    actionErrorMessage
} from "../src/routes/game/gameDisplay.ts";

test("two-card discard is disabled with an explanation", () => {
    const state = discardState(2, 100, 15);
    assert.equal(state.enabled, false);
    assert.match(state.reason, /only two cards/);
});

test("action price tooltips include the configured cost", () => {
    assert.equal(actionPriceTooltip("deckDraw", { DeckDrawCost: 5 }), "Deck draw. Costs 5 credits.");
    assert.equal(actionPriceTooltip("discard", { DiscardCosts: [15, 20, 25] }, 1), "Discard one card. Costs 20 credits.");
});

test("socket errors have a readable fallback", () => {
    assert.equal(actionErrorMessage({ message: "You must keep at least two cards" }), "You must keep at least two cards");
    assert.equal(actionErrorMessage({}), "That action could not be completed.");
});

test("side pot display names eligible players", () => {
    const summary = sidePotSummary(
        [
            { credits: 30, eligiblePlayers: [2, 3] },
            { credits: 90, eligiblePlayers: [1, 2, 3] }
        ],
        [
            { id: 1, username: "a" },
            { id: 2, username: "b" },
            { id: 3, username: "c" }
        ]
    );
    assert.equal(summary, "Side 1: 30 (b, c) · Main: 90 (a, b, c)");
});
