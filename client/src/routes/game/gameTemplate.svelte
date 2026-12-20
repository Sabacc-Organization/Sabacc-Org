<script lang="ts">
    import { Socket, io } from "socket.io-client";
    import { onDestroy, onMount } from 'svelte';
    import { page } from "$app/stores";
    import {
        socket,
        turnSound,
        game,
        u_dex,
        game_variant,
        game_id,
        dataToRender,
        header,
        theme,
        username,
        sessionToken,
        dark,
        cardDesign,
        resetGameStores,
        tooltip,
        actionError,
        connectionStatus
    } from './sharedValues'
    import {
        requestGameUpdate,
        updateClientGame,
        updateClientInfo,
        camelToSpaced,
        quitGame
    } from './gameLogic'

    // Template Components
    import GameInfo from "./gameInfo.svelte";
    import PlayerStuff from "./playerStuff.svelte";
    import ActionBox from "./actionBox.svelte";
    import GamePlayback from "./gamePlayback.svelte";
    import { sidePotSummary } from "./gameDisplay";

    // Data passed from +page.svelte
    export let _game_variant: string;
    export let _username: string;
    export let _sessionToken: string;
    export let _dark: boolean;
    export let _cardDesign: string;
    export let _theme: string;

    // Updating sharedValues according to passed data
    $game_variant = _game_variant;
    $username = _username;
    $sessionToken = _sessionToken;
    $dark = _dark;
    $cardDesign = _cardDesign;
    $theme = _theme;

    //cards are handled differently on different versions, so I export them to let each version decide for itself what to do.
    export let renderCard;
    export let renderBack;

    export const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;
    export const FRONTEND_URL = import.meta.env.VITE_FRONTEND_URL;

    let xMousePos = 0
    let yMousePos = 0
    $: sittingOutNames = (($game["players"] ?? []) as {lastAction?: string, username: string}[])
        .filter((player) => player.lastAction === "sits out")
        .map((player) => player.username)
        .join(", ");

    onMount(() => {
        onmousemove = (event) => {
            xMousePos = event.pageX;
            yMousePos = window.innerHeight - event.pageY;
        }

        // defines a new socket object for real-time communication with server
        if (!BACKEND_URL) {
            $connectionStatus = "error";
            $actionError = "The game server address is not configured.";
            return;
        }

        $socket = io(BACKEND_URL, { reconnection: true, transports: ["websocket", "polling"] });

        $socket.on('connect_error', () => {
            $connectionStatus = "error";
            $actionError = "Could not reach the game server. Check that the backend is running, then reload.";
        });

        $socket.io.on('error', () => {
            $connectionStatus = "error";
            $actionError = "Could not reach the game server. Check that the backend is running, then reload.";
        });

        // Reconnects reuse this socket, so request a fresh snapshot instead of adding listeners again.
        $socket.on('connect', () => {
            $connectionStatus = "connected";
            if ($actionError.startsWith("Could not reach the game server")) {
                $actionError = "";
            }
            requestGameUpdate();
        });

        $socket.on('disconnect', () => {
            $connectionStatus = "disconnected";
        });

        $socket.on('actionError', (payload: {message?: string}) => {
            $actionError = payload?.message || "That action could not be completed.";
            window.setTimeout(() => {
                if ($actionError === (payload?.message || "That action could not be completed.")) {
                    $actionError = "";
                }
            }, 6000);
        });

        // when the server responds to a game update request or receives new information, it will pass that info on to updateClientGame as serverInfo
        $socket.on('gameUpdate', (serverInfo: any) => {
            updateClientGame(serverInfo);
        });

        // sometimes the server wants to give the client information that only applies to them, such as their user ID.
        // clientUpdate is accessed when the server doesn't want to give that info to every client. it also give the updated game in serverInfo
        // updateClientGame is called within updateClientInfo. updateClientInfo is only called when first logging on.
        $socket.on('clientUpdate', (serverInfo: any) => {
            updateClientInfo(serverInfo);
        });

        // defining the Audio to be play upon your turn (it wouldnt work if i put it outside of onMount)
        $turnSound = new Audio("/move-sound.mp3");
    });

    onDestroy(() => {
        if ($socket) {
            $socket.removeAllListeners();
            $socket.disconnect();
            resetGameStores();
        }
    });
</script>

<svelte:head>
  <title>Sabacc: Game {$game_id}</title>
</svelte:head>

<link rel="stylesheet" href="/styles/main/styles-game.css">
{#if $theme === "modern"}
    <link rel="stylesheet" href="/styles/modern/modern-game.css">
    <link rel="stylesheet" href="/styles/modern/modern-players.css">
    <link rel="stylesheet" href="/styles/modern/modern-mobile.css">
    {#if $game_variant === "kessel"}
        <link rel="stylesheet" href="/styles/modern/modern-kessel.css">
    {/if}
{:else}
    <h3 style:color="red">You are using a theme that is no longer supported!</h3>
    <h3>Please go to <a href="/settings">Settings</a> to change your theme</h3>
    <br>
    <br>
{/if}

{#if $actionError}
    <div class="action-error-banner" role="alert">
        <span>{$actionError}</span>
        <button type="button" on:click={() => {$actionError = ""}}>Dismiss</button>
    </div>
{/if}

{#if $connectionStatus !== "connected"}
    <p class="connection-status" role="status">
        {#if $connectionStatus === "error"}
            Game server unavailable. Waiting to reconnect…
        {:else if $connectionStatus === "disconnected"}
            Reconnecting to the game…
        {:else}
            Connecting to the game…
        {/if}
    </p>
{/if}

{#if !$dataToRender}
    <p>Loading game…</p>
{:else}
    <h1 class="header">{$header}</h1>
    <h2 class="header">round {$game["cycle_count"] + 1} during {camelToSpaced($game["phase"])} phase</h2>
    {#if $game_variant === "corellian_spike" || $game_variant === "traditional"}
        <p class="round-clarity">Antes this round: {$game["settings"]?.["HandPotAnte"] ?? 5} to the hand pot and {$game["settings"]?.["SabaccPotAnte"] ?? 10} to the Sabacc pot per active player.</p>
    {/if}
    {#if Array.isArray($game["hand_pot"]) && $game["hand_pot"].length > 1}
        <p class="round-clarity">{sidePotSummary($game["hand_pot"], $game["players"] ?? [])}</p>
    {/if}
    {#if sittingOutNames}
        <p class="round-clarity">Sitting out: {sittingOutNames}</p>
    {/if}
    
    <div id="tableCont">
        <div id="table"></div>
        <h2 id="pAction" class:playing={$u_dex != -1}>{$game["p_act"]}</h2>
        <GameInfo {renderCard} {renderBack} />

        {#each $game["players"] as p, i}
            <PlayerStuff {p} {i} {renderCard} {renderBack}/>
        {/each}

        <ActionBox {renderCard}/>
    </div>

    {#if $game["move_history"] !== undefined && $game["move_history"] !== null}
        <GamePlayback />
    {/if}

    {#if $game_variant === 'traditional' || $game_variant === 'corellian_spike' || $game_variant === 'kessel'}
        <div style="text-align: center; margin: 10px;">
            <button on:click={quitGame} class="btn btn-danger" style="background-color: red; color: white; padding: 10px 20px; font-size: 16px; border: none; border-radius: 5px; cursor: pointer;">
                Quit Game
            </button>
        </div>
    {/if}

    <br>

    <h5>Game Settings</h5>
    <table class="game-settings-display-table">
        <tr>
            <th>Setting</th>
            <th>Value</th>
        </tr>
        {#each Object.keys($game["settings"]) as key}
            <tr>
                <td>{key}</td>
                <td>{$game["settings"][key]}</td>
            </tr>
        {/each}
    </table>

    <br>

    {#if $theme == 'modern'}
        <div class="credit-attribution-container">
            <div class="credit-attribution">
                <a href="http://creativecommons.org/licenses/by-sa/4.0/"><div id="jacob-densford-credit-attribution"></div></a>
                <a href="http://creativecommons.org/licenses/by-sa/4.0/">Credit to Jacob Densford for table and betting chip design</a>
            </div>
        </div>
        <div class="mobileActSpacer"></div>
    {/if}

    <div class="tooltip-box" style="bottom: {yMousePos}px; left: {xMousePos}px; display: {$tooltip === ""? "none":"block"};">
        <p>{@html $tooltip}</p>
    </div>
{/if}

<style>
    .action-error-banner {
        display: flex;
        justify-content: space-between;
        gap: 12px;
        align-items: center;
        margin: 12px auto;
        max-width: 720px;
        padding: 10px 14px;
        border-radius: 6px;
        background: #7a1f1f;
        color: white;
    }
    .connection-status {
        text-align: center;
    }
    .round-clarity {
        text-align: center;
        margin: 4px auto;
        max-width: 720px;
        padding: 0 12px;
    }
</style>
