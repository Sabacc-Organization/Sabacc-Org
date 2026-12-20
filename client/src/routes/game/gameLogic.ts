import { get } from 'svelte/store';
import {
    socket,
    username,
    game_id,
    game_variant,
    backupServerInfo,
    currentMove,
    game,
    movesDone,
    user_id,
    turnSound,
    dataToRender,
    activePlayers,
    u_dex,
    thisPlayer,
    orderedPlayers,
    header,
    isWaitingOnClick,
    sessionToken,
    betCreds,
    potsActive,
    betErr,
    raising,
    chipInput,
    followAmount,
    raiseAmount,
    cardBool,
    tradeCard,
    tradeType,
    alderaanActive,
    shiftActive,
    greatestBet,
} from './sharedValues';

export function requestGameUpdate() {
    // client info to send to server so it knows who its sending this info back to.
    // Only for logged in users
    let clientInfo = {
        "username": get(username) != undefined? get(username):"",
        "token": get(sessionToken),
        "game_id": get(game_id) != undefined? get(game_id):"invalid :(",
        "game_variant": get(game_variant)
    }

    get(socket)!.emit('getGame', clientInfo);
}

export function updateClientGame(serverInfo: any) {

    backupServerInfo.set(serverInfo);

    currentMove.set(null);

    for (let key in serverInfo['gata']){
        game.update((value) => {
            value[key] = serverInfo['gata'][key];
            return value;
        });
    }

    if (get(game)["move_history"] !== undefined && get(game)["move_history"] !== null) {
        movesDone.set(get(game)["move_history"].length);
    }

    updateGame(serverInfo)

    if (get(game)["player_turn"] === get(user_id)) {
        get(turnSound)?.play()?.catch(() => {});
    }
    dataToRender.set(true);
}

export function updateGame(info:any) {
    // sets all player specific elements, such as hands and bets

    let players: {[id: string]: any}[] = get(game)["players"];
    activePlayers.set([]);

    greatestBet.set(0);
    players.forEach((element : any) => {
        if (get(user_id) === element['id']) {
            u_dex.set(players.indexOf(element));
            thisPlayer.set(element);
        }
        if (!element['folded']) {
            activePlayers.update((value) => [...value, element]);
        }
        if (element['bet'] > get(greatestBet)) {
            greatestBet.set(element['bet']);
        }
    });

    // sets players, and sets orderedPlayers to the correct length in case of a fold.
    orderedPlayers.set([... players]);

    // If player is in game, make orderedPlayers proper
    if (get(u_dex) != -1) {
        for (let i = 0; i < players.length; i++) {
            orderedPlayers.update((value) => {
                value[i] = players[(i + get(u_dex)) % players.length];
                return value
            });
        }
    }

    let ps: any[] = [];

    // Prepare header var (p vs. p vs. p)
    header.set("");

    for (let i = 0; i < players.length; i++) {
        // Add vs. except on first loop through
        if (i != 0) {
            header.update((value) => value + " vs. ");
        }

        ps[i] = players[i]["username"];

        header.update((value) => value + players[i]["username"]);
    }
}

export function updateClientInfo(serverInfo: any){
    if (get(username) === serverInfo["username"]) {
        // Set user ID
        user_id.set(serverInfo["user_id"]);
    }
    updateClientGame(serverInfo);
}

export function clickOrDblclick(clickFunction: () => void, dblclickFunction: () => void, delay: number = 500) {
    if (get(isWaitingOnClick) === true){
        isWaitingOnClick.set(false);
        dblclickFunction();
    } else {
        isWaitingOnClick.set(true);
        setTimeout(() => {
            if (get(isWaitingOnClick) === true){
                isWaitingOnClick.set(false);
                clickFunction()
            }
        }, delay);
    }
}

export function camelToSpaced(camel: string) {
    let spaced = ""
    let charVal: number;
    for (let i = 0; i < camel.length; i++) {
        charVal = camel.charCodeAt(i)
        if (65 <= charVal && charVal <= 90){
            spaced += " "
            spaced += String.fromCharCode(charVal + 32)
        } else {
            spaced += camel.charAt(i)
        }
    }
    return spaced;
}

export function numOfActivePlayers() {
    let players = get(game)["players"];
    let num = 0;
    for (let i = 0; i < players.length; i++) {
        if (!players[i]['folded']) {
            num++;
        }
    }
    return num;
}

export function bet(action: string) {
    let players = get(game)["players"];
    if (get(potsActive) === true) {
        if ((isNaN(get(betCreds)!) || get(betCreds)! < 0 || get(betCreds)! > players[get(u_dex)]['credits']) && action != "fold") {
            betErr.set("Please input a number of credits you would like to bet(an integer 0 to " + players[get(u_dex)]['credits'] + ")");
        } else {

            let clientInfo = {
                "username": get(username),
                "token": get(sessionToken),
                "game_id": get(game_id),
                "game_variant": get(game_variant),
                "action": action,
                "amount": get(betCreds)
            }
            get(socket)!.emit('gameAction', clientInfo);
        }
        raising.set(false);
        betCreds.set(0);
    }
}

export function check() {
    betCreds.set(0);
    bet("check");
}

export function handleChipPress(chipValue: number){
    if (get(chipInput) === true){
        betCreds.update((value) => value! + chipValue);
    }
}

export function call() {
    betCreds.set(get(followAmount));
    bet("call");
}

export function allIn() {
    if (get(potsActive) !== true) return;
    let clientInfo = {
        "username": get(username),
        "token": get(sessionToken),
        "game_id": get(game_id),
        "game_variant": get(game_variant),
        "action": "allIn"
    }
    get(socket)!.emit('gameAction', clientInfo);
    raising.set(false);
    betCreds.set(0);
}

export function raise() {
    if (get(betCreds)! > get(raiseAmount) && get(betCreds)! <= get(game)["players"][get(u_dex)]['credits']) {
        bet("raise");
    }
    else {
        betErr.set("Invalid amount of credits");
    }
}

export function fold() {
    bet("fold");
}

// card phase
export function kesselDiscard(keep: boolean){
    if (get(game)["phase"] !== "discard" || get(game)["player_turn"] !== get(user_id)) {
        return;
    }
    let clientInfo = {
        "username": get(username),
        "token": get(sessionToken),
        "game_id": get(game_id),
        "game_variant": get(game_variant),
        "action": "discard",
        "keep": keep
    }

    get(socket)!.emit('gameAction', clientInfo);
}

export function kesselDiscardCard(card: "negative" | "positive" | "extra") {
    const extraIsNegative = !!get(thisPlayer)?.["extraCardIsNegative"];
    if (card === "extra") {
        kesselDiscard(false);
        return;
    }
    // You may only replace the original card of the same sign as the drawn card.
    if ((card === "negative") === extraIsNegative) {
        kesselDiscard(true);
    }
}

function corellianActionCost(action: string): number {
    const settings = get(game)?.["settings"] ?? {};
    const cycle = get(game)?.["cycle_count"] ?? 0;
    const discardCosts = settings["DiscardCosts"] ?? [15, 20, 25];
    if (action === "deckDraw") return settings["DeckDrawCost"] ?? 5;
    if (action === "discardDraw") return settings["DiscardDrawCost"] ?? 10;
    if (action === "deckTrade") return settings["DeckTradeCost"] ?? 10;
    if (action === "discardTrade") return settings["DiscardTradeCost"] ?? 15;
    if (action === "discard") return discardCosts[Math.min(cycle, discardCosts.length - 1)];
    return 0;
}

export function card(action: string) {
    if (get(cardBool) === true) {
        if (get(game_variant) === "corellian_spike") {
            const credits = get(thisPlayer)?.["credits"] ?? 0;
            const cost = corellianActionCost(action);
            if (cost > credits) {
                betErr.set(`That action costs ${cost} credits, and you only have ${credits}.`);
                return;
            }
            const hand = (get(thisPlayer) as {[id: string]: any} | null)?.["hand"];
            if (action === "discard" && (hand?.length ?? 0) <= 2) {
                betErr.set("You cannot discard with only two cards.");
                return;
            }
        }

        let clientInfo = {
            "username": get(username),
            "token": get(sessionToken),
            "game_id": get(game_id),
            "game_variant": get(game_variant),
            "action": action,
            "trade": get(tradeCard)
        }

        get(socket)!.emit('gameAction', clientInfo);
        tradeType.set('none');
    }
}

export function draw(type: string) {
    if (get(game_variant) !== 'traditional') {
        card(type);
    } else {
        card("draw");
    }
}

export function tradeBtn(type: string) {
    tradeType.set(type);
}

export function trade(traCard: {'val':number, 'suit':string, 'prot':boolean}) {
    tradeCard.set(traCard);
    if (get(tradeType) === 'traditional') {
        card("trade");
    } else {
        card(get(tradeType));
    }
}

export function stand() {
    card("stand");
}

export function alderaan() {
    if (get(alderaanActive) === true) {
        card("alderaan");
    }
}

export function shift() {
    if (get(shiftActive) === true) {

        let clientInfo = {
            "username": get(username),
            "token": get(sessionToken),
            "game_id": get(game_id),
            "game_variant": get(game_variant),
            "action": "shift"
        }

        get(socket)!.emit('gameAction', clientInfo);
    }
}

export function shiftTokenUse(shiftToken: string) {
    const currentPlayer = get(thisPlayer) as {[id: string]: any} | null;
    if (["draw", "discard"].includes(get(game)["phase"]) && get(game)["player_turn"] === get(user_id) && currentPlayer?.["shiftTokens"]?.includes(shiftToken)) {

        let clientInfo = {
            "username": get(username),
            "token": get(sessionToken),
            "game_id": get(game_id),
            "game_variant": get(game_variant),
            "action": "shiftTokenUse",
            "shiftToken": shiftToken
        }

        get(socket)!.emit('gameAction', clientInfo);
    }
}

export function diceRoll() {
    if (["imposterRoll", "shiftTokenRoll"].includes(get(game)["phase"]) && get(game)["player_turn"] === get(user_id)) {
        let action = get(game)["phase"] === "imposterRoll"? "imposterRoll" : "shiftTokenDetail";

        let clientInfo = {
            "username": get(username),
            "token": get(sessionToken),
            "game_id": get(game_id),
            "game_variant": get(game_variant),
            "action": action
        }

        get(socket)!.emit('gameAction', clientInfo);
    }
}

export function dieChoice(index: number) {
    if (["imposterChoice", "shiftTokenDieChoice"].includes(get(game)["phase"]) && get(game)["player_turn"] === get(user_id)) {
        let action = get(game)["phase"] === "imposterChoice"? "imposterChoice" : "shiftTokenDetail";

        let clientInfo = {
            "username": get(username),
            "token": get(sessionToken),
            "game_id": get(game_id),
            "game_variant": get(game_variant),
            "action": action,
            "die": index
        }

        get(socket)!.emit('gameAction', clientInfo);
    }
}

export function shiftTokenSelect(shiftToken: string){
    if (get(game)["player_turn"] === get(user_id) && get(game)["phase"] === "shiftTokenSelect") {

        let clientInfo = {
            "username": get(username),
            "token": get(sessionToken),
            "game_id": get(game_id),
            "game_variant": get(game_variant),
            "shiftToken": shiftToken,
            "action": "shiftTokenSelect"
        }

        get(socket)!.emit('gameAction', clientInfo);
    }
}

export function playerSelect(playerId: number) {
    if (get(game)["phase"] === "shiftTokenPlayer" && get(game)["player_turn"] === get(user_id)) {

        let clientInfo = {
            "username": get(username),
            "token": get(sessionToken),
            "game_id": get(game_id),
            "game_variant": get(game_variant),
            "action": "shiftTokenDetail",
            "player": playerId
        }

        get(socket)!.emit('gameAction', clientInfo);
    }
}

export function nextHand() {
    if (get(game)["phase"] === "reveal" && get(game)["player_turn"] === get(user_id)) {
        let clientInfo = {
            "username": get(username),
            "token": get(sessionToken),
            "game_id": get(game_id),
            "game_variant": get(game_variant),
            "action": "nextHand"
        }

        get(socket)!.emit('gameAction', clientInfo);
    }
}

export function playAgain() {
    let clientInfo = {
        "username": get(username),
        "token": get(sessionToken),
        "game_id": get(game_id),
        "game_variant": get(game_variant),
        "action": "playAgain"
    }

    get(socket)!.emit('gameAction', clientInfo);
}

export function playback(index: number) {
    if (get(game)["move_history"] === null || get(game)["move_history"] === undefined) {
        return;
    }
    if (index >= get(game)["move_history"].length || index < -1) {
        return;
    }
    game.set(JSON.parse(JSON.stringify(get(backupServerInfo)!["gata"])));
    
    for (let i = get(game)["move_history"].length - 1; i > index; i--) {
        for (const [key, value] of Object.entries(get(game)["move_history"][i])) {
            game.update((game) => {
                game[key] = value;
                return game
            });
        }
    }
    currentMove.set(index);

    updateGame(backupServerInfo);
}

export function quitGame() {
    const variant = get(game_variant);
    if (variant !== 'traditional' && variant !== 'corellian_spike' && variant !== 'kessel') {
        return;
    }

    if (confirm("Are you sure you want to quit the game?")) {
        let clientInfo = {
            "username": get(username),
            "token": get(sessionToken),
            "game_id": get(game_id),
            "game_variant": variant,
            "action": "quit"
        }

        get(socket)!.emit('gameAction', clientInfo);

        // Redirect to home page after quitting
        window.location.href = '/';
    }
}

export function playback_back() {
    if (get(game)["move_history"] === null || get(game)["move_history"] === undefined) {
        return;
    }

    if (get(currentMove) === -1) {
        return;
    }

    for (const [key, value] of Object.entries(get(game)["move_history"][get(currentMove)!])) {
        if (key != "timestamp") {
            game.update((game) => {
                game[key] = value;
                return game;
            });
        }
    }
    currentMove.update((value) => value!-1);

    updateGame(backupServerInfo);
}

export function playback_forward() {
    playback(get(currentMove)! + 1);
}