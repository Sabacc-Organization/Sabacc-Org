/** @type {import('./$types').Actions} */

import { checkSession, SESSION_COOKIE } from "$lib";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;

import { redirect } from '@sveltejs/kit';

/** @type {import('./$types').PageServerLoad} */
export async function load({ cookies, platform }) {
    const token = cookies.get(SESSION_COOKIE);
    if (!token) {
        throw redirect(303, "/login");
    }

	if (await checkSession(token, BACKEND_URL) === null) {
        throw redirect(303, "/login");
    }
}
