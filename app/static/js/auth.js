"use strict";

(() => {
    const AUTH_API = "/auth";

    async function apiRequest(path, options = {}) {
        const headers = {
            Accept: "application/json",
            ...(options.headers || {}),
        };

        return fetch(`${AUTH_API}${path}`, {
            ...options,
            headers,
            credentials: "same-origin",
            cache: "no-store",
            redirect: "error",
        });
    }

    function showMessage(element, message) {
        if (element) {
            element.textContent = message;
        }
    }

    function setBusy(button, busy) {
        if (button) {
            button.disabled = busy;
        }
    }

    async function getCurrentAccount() {
        const response = await apiRequest("/me");

        if (response.status === 401) {
            return null;
        }

        if (!response.ok) {
            throw new Error("Account request failed");
        }

        return response.json();
    }

    async function getCsrfToken() {
        const response = await apiRequest("/csrf");

        if (response.status === 401) {
            return null;
        }

        if (!response.ok) {
            throw new Error("CSRF request failed");
        }

        const data = await response.json();

        if (
            typeof data.csrf_token !== "string" ||
            !data.csrf_token
        ) {
            throw new Error("Invalid CSRF response");
        }

        return data.csrf_token;
    }

    function initializeRegistration() {
        const form = document.getElementById(
            "register-form"
        );

        if (!form) {
            return;
        }

        const message = document.getElementById(
            "register-message"
        );

        const button = form.querySelector(
            'button[type="submit"]'
        );

        form.addEventListener("submit", async (event) => {
            event.preventDefault();

            const data = new FormData(form);

            const password = String(
                data.get("password") || ""
            );

            const confirmation = String(
                data.get("confirm_password") || ""
            );

            showMessage(message, "");

            if (password !== confirmation) {
                showMessage(
                    message,
                    "Passwords do not match."
                );

                return;
            }

            if (
                password.length < 15 ||
                password.length > 128
            ) {
                showMessage(
                    message,
                    "Password must contain 15 to 128 characters."
                );

                return;
            }

            setBusy(button, true);

            try {
                const response = await apiRequest(
                    "/register",
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                        },
                        body: JSON.stringify({
                            display_name: String(
                                data.get("display_name") || ""
                            ),
                            email: String(
                                data.get("email") || ""
                            ),
                            password,
                        }),
                    }
                );

                if (response.status === 201) {
                    form.reset();

                    window.location.replace(
                        "/web/login?registered=1"
                    );

                    return;
                }

                if (response.status === 409) {
                    showMessage(
                        message,
                        "Unable to register this account."
                    );
                } else if (response.status === 422) {
                    showMessage(
                        message,
                        "Check your registration information."
                    );
                } else {
                    showMessage(
                        message,
                        "Registration could not be completed."
                    );
                }

            } catch {
                showMessage(
                    message,
                    "Unable to connect. Please try again."
                );

            } finally {
                setBusy(button, false);
            }
        });

        setBusy(button, false);
    }

    function initializeLogin() {
        const form = document.getElementById(
            "login-form"
        );

        if (!form) {
            return;
        }

        const message = document.getElementById(
            "login-message"
        );

        const button = form.querySelector(
            'button[type="submit"]'
        );

        const parameters = new URLSearchParams(
            window.location.search
        );

        if (parameters.get("registered") === "1") {
            showMessage(
                message,
                "Account created. You can now log in."
            );
        }

        form.addEventListener("submit", async (event) => {
            event.preventDefault();

            const data = new FormData(form);

            showMessage(message, "");
            setBusy(button, true);

            try {
                const response = await apiRequest(
                    "/login",
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                        },
                        body: JSON.stringify({
                            email: String(
                                data.get("email") || ""
                            ),
                            password: String(
                                data.get("password") || ""
                            ),
                        }),
                    }
                );

                if (response.status === 200) {
                    form.reset();

                    window.location.replace(
                        "/web/account"
                    );

                    return;
                }

                if (
                    response.status === 401 ||
                    response.status === 422
                ) {
                    showMessage(
                        message,
                        "Invalid email or password."
                    );
                } else {
                    showMessage(
                        message,
                        "Login could not be completed."
                    );
                }

            } catch {
                showMessage(
                    message,
                    "Unable to connect. Please try again."
                );

            } finally {
                setBusy(button, false);
            }
        });

        setBusy(button, false);
    }

    async function logout(button) {
        const message = document.getElementById(
            "account-message"
        );

        setBusy(button, true);

        try {
            const csrf = await getCsrfToken();

            if (!csrf) {
                window.location.replace("/web/login");
                return;
            }

            const response = await apiRequest(
                "/logout",
                {
                    method: "POST",
                    headers: {
                        "X-CSRF-Token": csrf,
                    },
                }
            );

            if (
                response.status === 204 ||
                response.status === 401
            ) {
                window.location.replace("/web/login");
                return;
            }

            throw new Error("Logout failed");

        } catch {
            if (message) {
                showMessage(
                    message,
                    "Logout could not be completed. Try again."
                );
            } else {
                window.alert(
                    "Logout could not be completed. Try again."
                );
            }

        } finally {
            setBusy(button, false);
        }
    }

    function updateNavigation(account) {
        const guestNavigation = document.getElementById(
            "guest-navigation"
        );

        const playerNavigation = document.getElementById(
            "player-navigation"
        );

        if (guestNavigation) {
            guestNavigation.hidden = Boolean(account);
        }

        if (playerNavigation) {
            playerNavigation.hidden = !account;
        }
    }

    function renderAccount(account) {
        const accountPage = document.getElementById(
            "account-page"
        );

        if (!accountPage) {
            return;
        }

        if (!account) {
            window.location.replace("/web/login");
            return;
        }

        document.getElementById(
            "account-display-name"
        ).textContent = account.display_name;

        document.getElementById(
            "account-email"
        ).textContent = account.email;

        document.getElementById(
            "account-status"
        ).textContent = account.is_active
            ? "Active"
            : "Inactive";

        document.getElementById(
            "account-information"
        ).hidden = false;

        showMessage(
            document.getElementById("account-message"),
            ""
        );
    }

    async function refreshAuthentication() {
        try {
            const account = await getCurrentAccount();

            updateNavigation(account);
            renderAccount(account);

        } catch {
            updateNavigation(null);

            const information = document.getElementById(
                "account-information"
            );

            if (information) {
                information.hidden = true;
            }

            showMessage(
                document.getElementById("account-message"),
                "Account information is unavailable."
            );
        }
    }

    function initializeLogout() {
        for (const id of [
            "navigation-logout",
            "account-logout",
        ]) {
            const button = document.getElementById(id);

            if (button) {
                button.addEventListener("click", () => {
                    logout(button);
                });
            }
        }
    }

    initializeRegistration();
    initializeLogin();
    initializeLogout();
    window.addEventListener(
    "pagehide",
    () => {
            const information = document.getElementById(
                "account-information"
            );

            if (information) {
                information.hidden = true;
            }

            for (const id of [
                "account-display-name",
                "account-email",
                "account-status",
            ]) {
                const element = document.getElementById(id);

                if (element) {
                    element.textContent = "";
                }
            }
        }
    );

    // Revalidate authentication when the page is shown,
    // including browser back/forward cache restoration.
    window.addEventListener(
        "pageshow",
        refreshAuthentication
    );
})();