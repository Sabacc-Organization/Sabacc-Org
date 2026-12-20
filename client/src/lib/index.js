// place files you want to import through the `$lib` alias in this folder.

export const SESSION_COOKIE = "session";

export const sessionCookieOptions = {
    path: "/",
    httpOnly: true,
    secure: false,
    sameSite: "lax",
    maxAge: 60 * 60 * 24 * 30
};

const legacyCookieClear = {
    path: "/",
    httpOnly: false,
    secure: false
};

/**
 * Remove leftover username/password cookies from the old login flow.
 * @param {any} cookies
 */
export function clearLegacyAuthCookies(cookies) {
    cookies.delete("username", legacyCookieClear);
    cookies.delete("password", legacyCookieClear);
}

/**
 * @param {any} cookies
 * @param {string} token
 */
export function setSessionCookie(cookies, token) {
    clearLegacyAuthCookies(cookies);
    cookies.set(SESSION_COOKIE, token, sessionCookieOptions);
}

/**
 * @param {any} cookies
 */
export function clearSessionCookie(cookies) {
    cookies.delete(SESSION_COOKIE, {
        path: "/",
        httpOnly: true,
        secure: false
    });
    clearLegacyAuthCookies(cookies);
}

/**
 * @param {string} username
 * @param {string} password
 * @param {string} BACKEND_URL
 */
export async function loginWithPassword(username, password, BACKEND_URL) {
    try {
        const response = await fetch(BACKEND_URL + "/login", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ username, password })
        });
        const res = await response.json();
        if (response.ok && res.token) {
            return res;
        }
        return null;
    } catch (e) {
        console.log(e);
        return null;
    }
}

/**
 * @param {string} token
 * @param {string} BACKEND_URL
 */
export async function checkSession(token, BACKEND_URL) {
    if (!token) {
        return null;
    }

    try {
        const response = await fetch(BACKEND_URL + "/session", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ token })
        });
        const res = await response.json();
        if (response.ok) {
            return res;
        }
        return null;
    } catch (e) {
        console.log(e);
        return null;
    }
}

/**
 * @param {string} token
 * @param {string} BACKEND_URL
 */
export async function logoutSession(token, BACKEND_URL) {
    if (!token) {
        return;
    }
    try {
        await fetch(BACKEND_URL + "/logout", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ token })
        });
    } catch (e) {
        console.log(e);
    }
}

/**
 * Kept so older call sites can still validate credentials during login.
 * @param {string} username
 * @param {string} password
 * @param {string} BACKEND_URL
 */
export async function checkLogin(username, password, BACKEND_URL) {
    const result = await loginWithPassword(username, password, BACKEND_URL);
    return result !== null;
}

/**
 * @param {string} token
 * @param {string} BACKEND_URL
 */
export async function getPreferences(token, BACKEND_URL) {
    try {
        const response = await fetch(BACKEND_URL + "/preferences", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ token })
        });
        let res = await response.json();
        return await res;
    } catch (e) {
        console.log(e);
        return {"dark": true, "theme": "modern", "cardDesign": "pescado"};
    }
}

/**
 * @param {string} token
 * @param {string} BACKEND_URL
 */
export async function backendPostRequest(token, BACKEND_URL) {
    try {
        const response = await fetch(BACKEND_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ token })
        });

       return response.json();
    } catch (e) {
        console.log(e);
        return {};
    }
}

/**
 * @param {string} url
 */
export function customRedirect(url) {
    window.location.href = url;
}
