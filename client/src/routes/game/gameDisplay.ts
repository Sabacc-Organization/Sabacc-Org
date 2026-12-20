export function discardState(handSize: number, credits: number, discardCost: number) {
    if (handSize <= 2) {
        return {
            enabled: false,
            reason: "You cannot discard with only two cards. Draw or trade first if you want a larger hand."
        };
    }
    if (credits < discardCost) {
        return {
            enabled: false,
            reason: `Discard costs ${discardCost} credits, and you only have ${credits}.`
        };
    }
    return {
        enabled: true,
        reason: `Discard one card. Costs ${discardCost} credits.`
    };
}

export function actionPriceTooltip(action: string, settings: {[id: string]: any} = {}, cycleCount = 0) {
    const discardCosts = settings["DiscardCosts"] ?? [15, 20, 25];
    if (action === "deckDraw") return `Deck draw. Costs ${settings["DeckDrawCost"] ?? 5} credits.`;
    if (action === "discardDraw") return `Discard draw. Costs ${settings["DiscardDrawCost"] ?? 10} credits.`;
    if (action === "deckTrade") return `Trade a card with the deck. Costs ${settings["DeckTradeCost"] ?? 10} credits.`;
    if (action === "discardTrade") return `Take the top discard, then discard a card. Costs ${settings["DiscardTradeCost"] ?? 15} credits.`;
    if (action === "discard") {
        const cost = discardCosts[Math.min(cycleCount, discardCosts.length - 1)];
        return `Discard one card. Costs ${cost} credits.`;
    }
    return "";
}

export function sidePotSummary(handPot: {credits: number, eligiblePlayers: number[]}[], players: {id: number, username: string}[]) {
    if (!Array.isArray(handPot) || handPot.length <= 1) return "";
    const usernameById: {[id: number]: string} = {};
    for (const player of players) usernameById[player.id] = player.username;
    return handPot.map((pot, index) => {
        const label = index === handPot.length - 1 ? "Main" : `Side ${index + 1}`;
        const names = (pot.eligiblePlayers ?? []).map((id) => usernameById[id] ?? `#${id}`).join(", ");
        return `${label}: ${pot.credits} (${names})`;
    }).join(" · ");
}

export function actionErrorMessage(payload: {message?: string} | null | undefined) {
    return payload?.message || "That action could not be completed.";
}
