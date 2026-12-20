/** @type {import('./$types').Actions} */

import { checkSession, loginWithPassword, SESSION_COOKIE, setSessionCookie } from "$lib";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;

import { redirect } from '@sveltejs/kit';

/** @type {import('./$types').PageServerLoad} */
export async function load({ cookies, platform }) {
    const token = cookies.get(SESSION_COOKIE);
    if (!token) {
        return;
    }

    if (await checkSession(token, BACKEND_URL) === null) {
        return;
    }

    throw redirect(303, "/");
}

export const actions = {
    default: async ({cookies, request}) => {
        const formData = await request.formData();
        const username = formData.get('username')?.toString();
        const password = formData.get('password')?.toString();

        if (!username || !password) {
            return {error: "Missing required fields"};
        }

        const loginResult = await loginWithPassword(username, password, BACKEND_URL);
        if (!loginResult) {
            return {error: "Could not log in. Check the username and password, and that the game server is running."}
        }

        setSessionCookie(cookies, loginResult.token);
        throw redirect(303, "/");
    }
};
