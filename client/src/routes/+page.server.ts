/** @type {import('./$types').PageServerLoad} */

import { backendPostRequest, checkSession, SESSION_COOKIE } from "$lib";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;

export async function load({ cookies, platform }) {

    const token = cookies.get(SESSION_COOKIE);
    if (!token) {
        return {loggedIn: false};
    }

    const session = await checkSession(token, BACKEND_URL);
    if (!session) {
        return {loggedIn: false};
    }

    return {
        loggedIn: true,
        gamesData: await backendPostRequest(token, BACKEND_URL + "/")
    }
}
