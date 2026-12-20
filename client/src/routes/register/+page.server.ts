/** @type {import('./$types').Actions} */

import { checkSession, SESSION_COOKIE, setSessionCookie } from "$lib";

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
	default: async ({cookies, request}: {"cookies": any, "request": any}) => {
        const formData = await request.formData();
        const username = formData.get('username')?.toString();
        const password = formData.get('password')?.toString();
        const confirmationPassword = formData.get('confirmationPassword')?.toString();

        if (!username || !password || !confirmationPassword) {
            return {error: "Missing required fields"};
        }

        try {
            let requestData = {
                "username": username,
                "password": password,
                "confirmPassword": confirmationPassword
            }
    
            const response = await fetch(BACKEND_URL + "/register", {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestData)
            });
    
            let res = await response.json();
            if (response.ok && res.token) {
                setSessionCookie(cookies, res.token);
                throw redirect(303, "/");
            }
            return {error: res["message"]};
        } catch (e) {
            return {error: "Could not reach the game server. Try again in a moment."};
        }
	}
};
