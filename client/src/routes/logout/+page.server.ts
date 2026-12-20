/** @type {import('./$types').PageServerLoad} */

import { clearSessionCookie, logoutSession, SESSION_COOKIE } from "$lib";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;

export async function load({ cookies }) {
    const token = cookies.get(SESSION_COOKIE);
    await logoutSession(token ?? "", BACKEND_URL);
    clearSessionCookie(cookies);
}
