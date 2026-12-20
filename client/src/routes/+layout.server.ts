/** @type {import('./$types').PageServerLoad} */

import { checkSession, getPreferences, SESSION_COOKIE } from "$lib";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;

export async function load({ cookies, platform }) {

    const token = cookies.get(SESSION_COOKIE);
    if (!token) {
        return {
            loggedIn: false,
            dark: false,
            theme: "modern",
            cardDesign: "pescado"
        };
    }

    const session = await checkSession(token, BACKEND_URL);
    if (!session) {
        return {
            loggedIn: false,
            dark: false,
            theme: "modern",
            cardDesign: "pescado"
        };
    }

    let preferences: {"dark": boolean, "theme": string, "cardDesign": string} = await getPreferences(token, BACKEND_URL);

    return {
        loggedIn: true,
        username: session.username,
        dark: preferences["dark"],
        theme: preferences["theme"],
        cardDesign: preferences["cardDesign"]
    };
}
