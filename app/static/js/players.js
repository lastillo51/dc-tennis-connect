"use strict";

(() => {
    const SKILL_LABELS = Object.freeze({
        beginner: "Beginner",
        intermediate: "Intermediate",
        advanced: "Advanced"
    });

    const PREFERENCE_LABELS = Object.freeze({
        singles: "Singles",
        doubles: "Doubles",
        practice: "Practice",
        any: "Any"
    });

    class PlayerApiError extends Error {
        constructor(status) {
            super(`Player API request failed: ${status}`);
            this.status = status;
        }
    }

    function element(id) {
        return document.getElementById(id);
    }

    function showStatus(target, message, type = "info") {
        target.textContent = message;

        target.className =
            `player-alert player-alert-${type}`;
    }

    function redirectToLogin() {
        window.location.assign("/web/login");
    }

    function handleError(error, target) {
        if (error.status === 401) {
            redirectToLogin();
            return;
        }

        const messages = {
            403: "Your request could not be authorized. Reload the page and try again.",
            404: "The requested information is unavailable.",
            409: "Your request conflicts with existing information.",
            422: "Please check the information you entered.",
            429: "Too many requests. Please try again shortly."
        };

        showStatus(
            target,
            messages[error.status] ||
                "Unable to complete the request. Please try again.",
            "error"
        );
    }

    async function requestJson(path, options = {}) {
        const response = await fetch(path, {
            ...options,
            credentials: "same-origin",
            cache: "no-store",
            redirect: "error"
        });

        if (!response.ok) {
            throw new PlayerApiError(response.status);
        }

        return response.json();
    }

    async function requireAuthentication() {
        return requestJson("/auth/me");
    }

    async function getCsrfToken() {
        const data = await requestJson("/auth/csrf");

        if (
            typeof data.csrf_token !== "string" ||
            !data.csrf_token
        ) {
            throw new Error("CSRF token unavailable");
        }

        return data.csrf_token;
    }

    function normalizeText(value) {
        const result = value.trim();

        return result || null;
    }

    function updateCharacterCount(input, target, maximum) {
        target.textContent =
            `${input.value.length} / ${maximum} characters`;
    }

    function initializeProfilePage() {
        const form = element("player-profile-form");
        const fields = element("profile-fields");
        const status = element("profile-status");

        const skill = element("skill-level");
        const preference = element("playing-preference");

        const availability = element(
            "availability-description"
        );

        const bio = element("player-bio");
        const discoverable = element("profile-discoverable");

        const privacy = element("privacy-description");
        const saveButton = element("save-profile-button");

        let saving = false;
        let ready = false;

        function updatePrivacyDescription() {
            privacy.textContent = discoverable.checked
                ? "After saving, other registered players can discover your profile."
                : "After saving, your profile will not appear in player discovery.";
        }

        function updateCounters() {
            updateCharacterCount(
                availability,
                element("availability-count"),
                200
            );

            updateCharacterCount(
                bio,
                element("bio-count"),
                500
            );
        }

        function populateProfile(profile) {
            skill.value = profile.skill_level;
            preference.value = profile.playing_preference;

            availability.value =
                profile.availability_description || "";

            bio.value = profile.bio || "";

            discoverable.checked =
                profile.discoverable === true;

            updateCounters();
            updatePrivacyDescription();
        }

        async function loadProfile() {
            fields.disabled = true;

            try {
                await requireAuthentication();

                try {
                    const profile = await requestJson(
                        "/players/me/profile"
                    );

                    populateProfile(profile);

                    showStatus(
                        status,
                        "Your saved tennis profile is ready.",
                        "success"
                    );
                } catch (error) {
                    if (error.status !== 404) {
                        throw error;
                    }

                    form.reset();
                    discoverable.checked = false;

                    updateCounters();
                    updatePrivacyDescription();

                    showStatus(
                        status,
                        "Create your tennis profile to get started."
                    );
                }

                ready = true;
                fields.disabled = false;

            } catch (error) {
                ready = false;
                handleError(error, status);
            }
        }

        availability.addEventListener(
            "input",
            updateCounters
        );

        bio.addEventListener(
            "input",
            updateCounters
        );

        discoverable.addEventListener(
            "change",
            updatePrivacyDescription
        );

        form.addEventListener("submit", async (event) => {
            event.preventDefault();

            if (!ready || saving || !form.reportValidity()) {
                return;
            }

            const payload = {
                skill_level: skill.value,
                playing_preference: preference.value,
                availability_description:
                    normalizeText(availability.value),
                bio: normalizeText(bio.value),
                discoverable: discoverable.checked
            };

            saving = true;
            fields.disabled = true;

            saveButton.textContent = "Saving...";

            showStatus(status, "Saving your tennis profile...");

            try {
                const csrfToken = await getCsrfToken();

                const profile = await requestJson(
                    "/players/me/profile",
                    {
                        method: "PUT",
                        headers: {
                            "Content-Type": "application/json",
                            "X-CSRF-Token": csrfToken
                        },
                        body: JSON.stringify(payload)
                    }
                );

                populateProfile(profile);

                showStatus(
                    status,
                    "Your tennis profile was saved successfully.",
                    "success"
                );

            } catch (error) {
                handleError(error, status);

            } finally {
                saving = false;
                fields.disabled = false;

                saveButton.textContent =
                    "Save tennis profile";
            }
        });

        loadProfile();
    }

    function createTextElement(tag, className, value) {
        const node = document.createElement(tag);

        if (className) {
            node.className = className;
        }

        node.textContent = value;

        return node;
    }

    function createPlayerCard(player) {
        const card = document.createElement("article");

        card.className = "player-card";

        const heading = document.createElement("div");

        heading.className = "player-card-heading";

        const name =
            typeof player.display_name === "string"
                ? player.display_name
                : "Tennis player";

        const avatar = createTextElement(
            "span",
            "player-avatar",
            Array.from(name.trim())[0]?.toUpperCase() || "?"
        );

        avatar.setAttribute("aria-hidden", "true");

        const identity = document.createElement("div");

        identity.append(
            createTextElement(
                "h2",
                "player-card-name",
                name
            )
        );

        const skill =
            SKILL_LABELS[player.skill_level] || "Unspecified";

        const preference =
            PREFERENCE_LABELS[player.playing_preference] ||
            "Unspecified";

        identity.append(
            createTextElement(
                "p",
                "player-card-preferences",
                `${skill} · ${preference}`
            )
        );

        heading.append(avatar, identity);

        card.append(heading);

        card.append(
            createTextElement(
                "p",
                "player-card-bio",
                player.bio || "No biography provided."
            )
        );

        const availability = document.createElement("div");

        availability.className = "player-card-availability";

        availability.append(
            createTextElement(
                "strong",
                "",
                "General availability"
            ),
            createTextElement(
                "p",
                "",
                player.availability_description ||
                    "Not specified"
            )
        );

        card.append(availability);

        if (
            Number.isSafeInteger(player.player_id) &&
            player.player_id > 0 &&
            player.player_id <= 2147483647
        ) {
            const actions = document.createElement("div");

            actions.className = "player-actions";

            const invitationLink = document.createElement("a");

            invitationLink.className =
                "player-button player-button-primary";

            const params = new URLSearchParams({
                recipient_id: String(player.player_id)
            });

            invitationLink.href =
                `/web/matches/invite?${params.toString()}`;

            invitationLink.textContent = "Send match invitation";

            actions.append(invitationLink);

            card.append(actions);
        }

        return card;
    }

    function initializeDiscoveryPage() {
        const form = element("player-filter-form");
        const fields = element("player-filter-fields");

        const skill = element("filter-skill");
        const preference = element("filter-preference");
        const pageSize = element("player-page-size");

        const reset = element("reset-player-filters");
        const previous = element("previous-player-page");
        const next = element("next-player-page");

        const summary = element("player-page-summary");
        const status = element("discovery-status");
        const results = element("player-results");

        const MAX_OFFSET = 10000;

        let offset = 0;
        let limit = 20;
        let loading = false;
        let ready = false;
        let hasMore = false;

        let activeSkill = "";
        let activePreference = "";

        function updateControls() {
            fields.disabled = !ready || loading;

            previous.disabled =
                !ready || loading || offset === 0;

            next.disabled =
                !ready ||
                loading ||
                !hasMore ||
                offset + limit > MAX_OFFSET;
        }

        async function loadPlayers() {
            if (!ready || loading) {
                return;
            }

            loading = true;
            hasMore = false;

            updateControls();

            results.replaceChildren();

            results.setAttribute("aria-busy", "true");

            showStatus(status, "Loading players...");

            try {
                const params = new URLSearchParams({
                    limit: String(limit),
                    offset: String(offset)
                });

                if (activeSkill) {
                    params.set("skill_level", activeSkill);
                }

                if (activePreference) {
                    params.set(
                        "playing_preference",
                        activePreference
                    );
                }

                const data = await requestJson(
                    `/players/discover?${params.toString()}`
                );

                if (
                    !Array.isArray(data.items) ||
                    !Number.isInteger(data.total) ||
                    data.total < 0
                ) {
                    throw new Error("Invalid discovery response");
                }

                const fragment =
                    document.createDocumentFragment();

                for (const player of data.items) {
                    fragment.append(createPlayerCard(player));
                }

                results.replaceChildren(fragment);

                hasMore = data.has_more === true;

                const page = Math.floor(offset / limit) + 1;

                summary.textContent = `Page ${page}`;

                if (data.items.length === 0) {
                    showStatus(
                        status,
                        "No matching players found. Try changing your filters."
                    );
                } else {
                    const first = offset + 1;
                    const last = offset + data.items.length;

                    showStatus(
                        status,
                        `Showing ${first}-${last} of ${data.total} matching players.`,
                        "success"
                    );
                }

            } catch (error) {
                results.replaceChildren();

                handleError(error, status);

            } finally {
                loading = false;

                results.setAttribute("aria-busy", "false");

                updateControls();
            }
        }

        function applyFilters() {
            activeSkill = skill.value;
            activePreference = preference.value;
            limit = Number(pageSize.value);

            if (![10, 20, 50].includes(limit)) {
                limit = 20;
            }

            offset = 0;

            loadPlayers();
        }

        form.addEventListener("submit", (event) => {
            event.preventDefault();

            if (ready && !loading) {
                applyFilters();
            }
        });

        reset.addEventListener("click", () => {
            if (!ready || loading) {
                return;
            }

            form.reset();

            applyFilters();
        });

        previous.addEventListener("click", () => {
            if (ready && !loading && offset > 0) {
                offset = Math.max(0, offset - limit);

                loadPlayers();
            }
        });

        next.addEventListener("click", () => {
            if (
                ready &&
                !loading &&
                hasMore &&
                offset + limit <= MAX_OFFSET
            ) {
                offset += limit;

                loadPlayers();
            }
        });

        async function initialize() {
            updateControls();

            try {
                await requireAuthentication();

                ready = true;

                await loadPlayers();

            } catch (error) {
                handleError(error, status);

                results.setAttribute("aria-busy", "false");
            }
        }

        initialize();
    }

    if (element("player-profile-page")) {
        initializeProfilePage();
    }

    if (element("player-discovery-page")) {
        initializeDiscoveryPage();
    }
})();