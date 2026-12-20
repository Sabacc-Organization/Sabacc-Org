<script lang="ts">
    import { onMount } from "svelte";
    import { discardState, actionPriceTooltip, sidePotSummary, actionErrorMessage } from "../game/gameDisplay";

    const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;
    const discard = discardState(2, 85, 15);
    const sidePots = sidePotSummary(
        [
            { credits: 15, eligiblePlayers: [1] },
            { credits: 30, eligiblePlayers: [1, 2] },
            { credits: 30, eligiblePlayers: [1, 2, 3] }
        ],
        [
            { id: 1, username: "demo_host" },
            { id: 2, username: "demo_guest" },
            { id: 3, username: "demo_short" }
        ]
    );

    let backendStatus = "Checking the game server…";
    let backendReady = false;
    onMount(async () => {
        if (!BACKEND_URL) {
            backendStatus = "No backend URL is configured for this preview.";
            return;
        }
        try {
            const response = await fetch(BACKEND_URL + "/health", { method: "GET" });
            if (!response.ok) {
                backendStatus = "The game server answered, but the lobby could not be read.";
                return;
            }
            backendReady = true;
            backendStatus = "Connected to the game server.";
        } catch {
            backendStatus = "No local demo backend is reachable from this page. The showcase below still works without one.";
        }
    });
</script>

<svelte:head>
    <title>Sabacc: Demo</title>
</svelte:head>

<div class="demo-page">
    <h1>Sabacc revival demo</h1>
    <p>This page shows the current fixes. The showcase works on its own, including on the Cloudflare preview, with no backend required.</p>

    <section>
        <h2>Showcase</h2>
        <article>
            <h3>Side-pot breakdown</h3>
            <p>{sidePots}</p>
        </article>
        <article>
            <h3>Two-card discard rule</h3>
            <button type="button" disabled={!discard.enabled}>Discard</button>
            <p>{discard.reason}</p>
        </article>
        <article>
            <h3>Action prices</h3>
            <p title={actionPriceTooltip("deckDraw", { DeckDrawCost: 5 })}>Deck draw. Costs 5 credits.</p>
            <p title={actionPriceTooltip("discardDraw", { DiscardDrawCost: 10 })}>Discard draw. Costs 10 credits.</p>
            <p>{actionPriceTooltip("deckTrade", { DeckTradeCost: 10 })}</p>
        </article>
        <article>
            <h3>Corellian Spike antes</h3>
            <p>Antes this round: 5 to the hand pot and 10 to the Sabacc pot per active player.</p>
        </article>
        <article>
            <h3>Error banner</h3>
            <div class="banner" role="status">{actionErrorMessage({ message: "You must keep at least two cards" })}</div>
        </article>
        <article>
            <h3>Kessel quit, privacy, and SQLite</h3>
            <p>A Kessel player can quit, and the turn moves on or the game ends when one player remains. Spectators receive public state only: hidden hands and decks stay off their snapshot. Games are stored in SQLite.</p>
        </article>
    </section>

    <section>
        <h2>Live demo server</h2>
        <p>{backendStatus}</p>
        {#if backendReady}
            <p>Demo accounts, when the seeded server is running: <code>demo_host</code>, <code>demo_guest</code>, <code>demo_short</code>, <code>demo_kessel</code>. Password: <code>demo-pass</code>.</p>
            <p><a href="/login">Log in</a>, then open the seeded games from the home page.</p>
        {/if}
        <h3>Start it locally</h3>
        <pre>pip install -r server/pipRequirements.txt
cd server
python3 demo_suite.py --serve --frontend http://localhost:5173</pre>
        <p>In another terminal:</p>
        <pre>cd client
npm install
npm run dev</pre>
        <p>Then open <a href="http://localhost:5173/demo">http://localhost:5173/demo</a>. For a normal local server with WebSockets, run <code>python3 server/run_local.py</code> instead of <code>flask run</code>.</p>
    </section>
</div>

<style>
    .demo-page {
        max-width: 820px;
        margin: 0 auto;
        text-align: left;
    }
    section, article {
        margin: 16px 0;
        padding: 12px 14px;
        border: 1px solid rgba(127, 127, 127, 0.35);
        border-radius: 8px;
    }
    .banner {
        background: #7a1f1f;
        color: white;
        padding: 10px 12px;
        border-radius: 6px;
    }
    pre {
        white-space: pre-wrap;
        text-align: left;
        padding: 10px;
        background: rgba(127, 127, 127, 0.12);
        border-radius: 6px;
    }
    button:disabled {
        opacity: 0.6;
    }
</style>
