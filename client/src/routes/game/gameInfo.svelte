<script lang="ts">

    import {
        potsActive,
        game,
        u_dex,
        user_id,
        cardBool,
        alderaanActive,
        cardDesign,
        shiftActive,
        game_variant,
        tooltip
    } from "./sharedValues";

    import { 
        check,
        draw,
        alderaan,
        shift,
        diceRoll,
        dieChoice
    } from "./gameLogic";
    import { actionPriceTooltip, sidePotSummary } from "./gameDisplay";

    $: {
        if ($game["player_turn"] === $user_id) {

            if ($game["phase"] === "draw"){
                $cardBool = true;
            }

            if ($game["phase"] === "card") {
                $cardBool = true;
                if ($game["cycle_count"] != 0) {
                    $alderaanActive = true;
                }
            }

            if ($game["phase"] === "alderaan") {
                $cardBool = true;
                $alderaanActive = false;
            }
        } else {
            $cardBool = false;
            $alderaanActive = false;
        }
    }

    export let renderCard;
    export let renderBack;

    $: handPot = $game["hand_pot"];
    $: handPotTotal = Array.isArray(handPot)
        ? handPot.reduce((sum: number, pot: {credits?: number}) => sum + (pot.credits ?? 0), 0)
        : (handPot ?? 0);
    $: handPotBreakdown = (() => {
        if (!Array.isArray(handPot) || handPot.length <= 1) return "";
        const usernameById: {[id: number]: string} = {};
        for (const p of ($game["players"] ?? [])) {
            usernameById[p.id] = p.username;
        }
        const lines: string[] = [];
        for (let i = 0; i < handPot.length; i++) {
            const pot = handPot[i];
            const label = i === handPot.length - 1 ? "Main" : `Side ${i + 1}`;
            const names = (pot.eligiblePlayers ?? []).map((id: number) => usernameById[id] ?? `#${id}`).join(", ");
            lines.push(`${label}: ${pot.credits} (${names})`);
        }
        return lines.join("<br>");
    })();
</script>
<div id="gameInfo" class="parent" class:playing={$u_dex != -1}>

    {#if $game_variant !== "kessel"}
        <!-- svelte-ignore a11y-no-static-element-interactions -->
        <div on:dblclick={check} class:active={$potsActive} id="pots" class="child {$potsActive}">
            <h5>Sabacc: <span id="sabacc_pot">{$game["sabacc_pot"]}</span></h5>
            <h5
                on:mouseenter={() => { if (Array.isArray(handPot) && handPot.length > 1) $tooltip = handPotBreakdown; }}
                on:mouseleave={() => { if (Array.isArray(handPot) && handPot.length > 1) $tooltip = ""; }}
            >Hand: <span id="hand_pot">{handPotTotal}</span>{#if Array.isArray(handPot) && handPot.length > 1} <span class="sidePotIndicator">({handPot.length})</span>{/if}</h5>
        </div>
    {/if}

    {#if $game_variant !== "kessel"}
        <div class="cardsContainer">
            <div class="cardContainer">
                <!-- svelte-ignore a11y-click-events-have-key-events -->
                <!-- svelte-ignore a11y-no-static-element-interactions -->
                <div on:click={() => draw('deckDraw')}
                class:active={$cardBool} id="deck"
                class="card child"
                style="{renderBack($cardDesign)}"
                on:mouseenter={() => {$tooltip = $game_variant === "corellian_spike" ? actionPriceTooltip("deckDraw", $game["settings"] ?? {}) : "Deck draw."}}
                on:mouseleave={() => {$tooltip = ""}}></div>
            </div>

            {#if $game_variant === "corellian_spike"}
                <div class="cardContainer">
                    <!-- svelte-ignore a11y-click-events-have-key-events -->
                    <!-- svelte-ignore a11y-no-static-element-interactions -->
                    <div on:click={() => draw('discardDraw')}
                    class:active={$cardBool} id="discard"
                    class="card child"
                    style={renderCard($game['discard_pile'][$game['discard_pile'].length - 1])}
                    on:mouseenter={() => {$tooltip = actionPriceTooltip("discardDraw", $game["settings"] ?? {})}}
                    on:mouseleave={() => {$tooltip = ""}}></div>
                    <h5>{$cardDesign === "pescado"? "":$game['discard_pile'][$game['discard_pile'].length - 1]['val']}</h5>
                </div>
            {/if}
        </div>
    {:else}
        <div class="cardsContainer">
            <div class="cardContainer">
                <!-- svelte-ignore a11y-click-events-have-key-events -->
                <!-- svelte-ignore a11y-no-static-element-interactions -->
                <div on:click={() => draw('negativeDiscardDraw')}
                id="negativeDiscard"
                class="card child {$cardBool? "active":""}"
                style="{renderCard($game["negativeDiscard"].slice(-1)[0], true)}"
                on:mouseenter={() => {$tooltip = "Negative discard draw."}}
                on:mouseleave={() => {$tooltip = ""}}></div>
            </div>
            <div class="cardContainer">
                <!-- svelte-ignore a11y-click-events-have-key-events -->
                <!-- svelte-ignore a11y-no-static-element-interactions -->
                <div on:click={() => draw('negativeDeckDraw')}
                id="negativeDeck"
                class="card child {$cardBool? "active":""}"
                style="{renderBack(true)}"
                on:mouseenter={() => {$tooltip = "Negative deck draw."}}
                on:mouseleave={() => {$tooltip = ""}}></div>
            </div>
            <div class="cardContainer">
                <!-- svelte-ignore a11y-click-events-have-key-events -->
                <!-- svelte-ignore a11y-no-static-element-interactions -->
                <div on:click={() => draw('positiveDeckDraw')}
                id="positiveDeck"
                class="card child {$cardBool? "active":""}"
                style="{renderBack(false)}"
                on:mouseenter={() => {$tooltip = "Positive deck draw."}}
                on:mouseleave={() => {$tooltip = ""}}></div>
            </div>
            <div class="cardContainer">
                <!-- svelte-ignore a11y-click-events-have-key-events -->
                <!-- svelte-ignore a11y-no-static-element-interactions -->
                <div on:click={() => draw('positiveDiscardDraw')}
                id="positiveDiscard"
                class="card child {$cardBool? "active":""}"
                style="{renderCard($game["positiveDiscard"].slice(-1)[0], false)}"
                on:mouseenter={() => {$tooltip = "Positive discard draw."}}
                on:mouseleave={() => {$tooltip = ""}}></div>
            </div>
        </div>
    {/if}

    <!-- svelte-ignore a11y-click-events-have-key-events -->
    <!-- svelte-ignore a11y-no-static-element-interactions -->
    <span on:click={() => {$game_variant !== "kessel"? shift : diceRoll; $tooltip = ""}}
    class:shiftActive={$shiftActive || (["imposterRoll", "shiftTokenRoll"].includes($game["phase"]) && $game["player_turn"] === $user_id)}
    on:mouseenter={() => {$tooltip = $shiftActive || (["imposterRoll", "shiftTokenRoll"].includes($game["phase"]) && $game["player_turn"] === $user_id)? "Click to roll the dice." : $tooltip}}
    on:mouseleave={() => {$tooltip = ""}}
    class="dieContainer">
        {#if $game_variant !== "kessel"}
            <div id="dieOne" class="child die"></div>
            <div id="dieTwo" class="child die shift{$game["shift"]}"></div>
        {:else}
            <!-- svelte-ignore a11y-click-events-have-key-events -->
            <!-- svelte-ignore a11y-no-static-element-interactions -->
            <div on:click = {() => dieChoice(0)} id="dieOne" class="child die {["imposterChoice", "shiftTokenDieChoice"].includes($game["phase"]) && $game["player_turn"] === $user_id? "active" : ""}" style="background-image: url(/images/modern-theme-images/die/modern/{$game["dice"][0]}.png);"></div>
            <!-- svelte-ignore a11y-click-events-have-key-events -->
            <!-- svelte-ignore a11y-no-static-element-interactions -->
            <div on:click = {() => dieChoice(1)} id="dieTwo" class="child die {["imposterChoice", "shiftTokenDieChoice"].includes($game["phase"]) && $game["player_turn"] === $user_id? "active" : ""}" style="background-image: url(/images/modern-theme-images/die/modern/{$game["dice"][1]}.png);"></div>
        {/if}
    </span>

    {#if $game_variant === 'traditional'}
        <!-- svelte-ignore a11y-click-events-have-key-events -->
        <!-- svelte-ignore a11y-no-static-element-interactions -->
        <div on:click={alderaan}
        class:active={$alderaanActive}
        id="alderaan"
        class="child alderaan {$game["phase"]}Blown"
        on:mouseenter={() => {$tooltip = "Call Alderaan."}}
        on:mouseleave={() => {$tooltip = ""}}
        ></div>
    {/if}
</div>