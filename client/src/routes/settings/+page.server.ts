/** @type {import('./$types').Actions} */

import { checkSession, SESSION_COOKIE } from "$lib";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;

import { redirect } from '@sveltejs/kit';

/** @type {import('./$types').PageServerLoad} */
export async function load({ cookies }) {
    const token = cookies.get(SESSION_COOKIE);
    if (!token) {
        throw redirect(303, "/login");
    }

	if (await checkSession(token, BACKEND_URL) === null) {
        throw redirect(303, "/login");
    }

    return;
}

export const actions = {
	default: async ({cookies, request}: {"cookies": any, "request": any}) => {
        const formData = await request.formData();
        const dark = formData.get('dark')?.toString();
        const cardDesign = formData.get('cardDesign')?.toString();
        const theme = formData.get('theme')?.toString();

        if (!cardDesign || !theme) {
            return {error: "Missing required fields"};
        }

        let darkBool;

        if (dark === "on") {
            darkBool = true;
        } else {
            darkBool = false;
        }

        if (typeof cardDesign !== "string" || typeof theme !== "string") {
            return {error: "Invalid data type"}
        }

        if (cardDesign !== "classic" && cardDesign !== "auto" && cardDesign !== "dark" && cardDesign !== "light" && cardDesign !== "pescado") {
            return {error: "Invalid card design"}
        }

        if (theme !== "modern" && theme !== "rebels" && theme !== "solo" && theme !== "classic") {
            return {error: "Invalid theme"}
        }

        let requestData = {
            token: cookies.get(SESSION_COOKIE),
            dark: darkBool,
            theme: theme,
            cardDesign: cardDesign
        }

        fetch(BACKEND_URL + "/preferences", {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(requestData)
        });

        throw redirect(303, "/");
	}
};
