/** @type {import('./$types').PageServerLoad} */

import { SESSION_COOKIE } from "$lib";

export async function load({ cookies }) {
    return {
        sessionToken: cookies.get(SESSION_COOKIE) ?? null,
    }
}
