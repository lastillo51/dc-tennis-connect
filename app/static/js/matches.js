"use strict";

(() => {
    const MAX_ID = 2147483647;
    const MAX_OFFSET = 10000;

    const ACTIVE_STATUSES = new Set([
        "pending",
        "accepted"
    ]);

    const PREFERENCES = Object.freeze({
        singles: "Singles",
        doubles: "Doubles",
        practice: "Practice",
        any: "Any"
    });

    const SKILLS = Object.freeze({
        beginner: "Beginner",
        intermediate: "Intermediate",
        advanced: "Advanced"
    });

    const STATUS_LABELS = Object.freeze({
        pending: "Pending",
        accepted: "Accepted",
        declined: "Declined",
        cancelled: "Cancelled",
        completed: "Completed",
        expired: "Expired"
    });

    const CONFLICT_MESSAGES = Object.freeze({
        "An active invitation already exists":
            "You already have an active invitation with this player.",

        "Booking already has an active invitation":
            "This court booking is already associated with another active invitation.",

        "Player already has an overlapping booking":
            "One of the players already has a court booking during this time.",

        "Player already has an overlapping accepted match":
            "One of the players already has an accepted match during this time.",

        "Invitation is no longer pending":
            "This invitation is no longer pending. Refresh your matches.",

        "Match is no longer active":
            "This match is no longer active.",

        "Booking has already started":
            "Choose a future court booking.",

        "Booking is not confirmed":
            "The selected court booking is no longer confirmed.",

        "Match already has an associated booking":
            "This match already has an associated court booking.",

        "Cannot invite yourself":
            "You cannot send an invitation to yourself."
    });

    class MatchApiError extends Error {
        constructor(status, detail = "") {
            super(`Match API request failed: ${status}`);

            this.status = status;
            this.detail = detail;
        }
    }

    function element(id) {
        return document.getElementById(id);
    }

    function validId(value) {
        return (
            Number.isSafeInteger(value) &&
            value > 0 &&
            value <= MAX_ID
        );
    }

    function parseId(value) {
        if (
            typeof value !== "string" ||
            !/^[1-9]\d*$/.test(value)
        ) {
            return null;
        }

        const number = Number(value);

        return validId(number) ? number : null;
    }

    function labelFor(labels, value, fallback) {
        return Object.hasOwn(labels, value)
            ? labels[value]
            : fallback;
    }

    function createTextElement(tag, className, value) {
        const node = document.createElement(tag);

        if (className) {
            node.className = className;
        }

        node.textContent = String(value ?? "");

        return node;
    }

    function showStatus(target, message, type = "info") {
        target.hidden = false;

        target.className =
            `player-alert player-alert-${type}`;

        target.textContent = message;
    }

    function hideStatus(target) {
        target.hidden = true;
        target.textContent = "";
    }

    function redirectToLogin() {
        window.location.assign("/web/login");
    }

    function errorMessage(error) {
        if (error.status === 409) {
            return labelFor(
                CONFLICT_MESSAGES,
                error.detail,
                "This operation conflicts with an existing match or booking."
            );
        }

        const messages = {
            403: "You are not authorized to perform this operation.",
            404: "The requested player, match or booking is unavailable.",
            422: "Please check the information you entered.",
            429: "Too many requests. Please try again shortly."
        };

        return messages[error.status] ||
            "Unable to complete the request. Please try again.";
    }

    function handleError(error, target) {
        if (error.status === 401) {
            redirectToLogin();
            return;
        }

        showStatus(
            target,
            errorMessage(error),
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
            let detail = "";

            try {
                const data = await response.json();

                if (typeof data.detail === "string") {
                    detail = data.detail;
                }
            } catch {
                // Do not expose unexpected server responses.
            }

            throw new MatchApiError(
                response.status,
                detail
            );
        }

        return response.json();
    }

    async function getCurrentPlayer() {
        const account = await requestJson("/auth/me");

        if (!validId(account.id)) {
            throw new Error("Invalid account response");
        }

        return account;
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

    async function writeJson(path, method, body) {
        const csrfToken = await getCsrfToken();

        const headers = {
            "X-CSRF-Token": csrfToken
        };

        const options = {
            method,
            headers
        };

        if (body !== undefined) {
            headers["Content-Type"] = "application/json";
            options.body = JSON.stringify(body);
        }

        return requestJson(path, options);
    }

    function formatDateTime(value) {
        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return "Time unavailable";
        }

        return new Intl.DateTimeFormat("en-US", {
            timeZone: "America/New_York",
            weekday: "short",
            month: "short",
            day: "numeric",
            year: "numeric",
            hour: "numeric",
            minute: "2-digit",
            timeZoneName: "short"
        }).format(date);
    }

    function bookingLabel(booking) {
        const name =
            booking.court_name ||
            booking.facility_name ||
            `Booking #${booking.id}`;

        const unit = booking.unit_number
            ? ` · Court ${booking.unit_number}`
            : "";

        return (
            `${name}${unit} · ` +
            formatDateTime(booking.starts_at)
        );
    }

    function normalizeBookingResponse(data) {
        if (Array.isArray(data)) {
            return data;
        }

        if (Array.isArray(data.items)) {
            return data.items;
        }

        if (Array.isArray(data.bookings)) {
            return data.bookings;
        }

        throw new Error("Unexpected booking response");
    }

    async function getFutureBookings() {
        const data = await requestJson("/bookings/me");

        const bookings = normalizeBookingResponse(data);

        const now = Date.now();

        return bookings
            .filter(booking =>
                validId(booking.id) &&
                booking.status === "confirmed" &&
                new Date(booking.starts_at).getTime() > now
            )
            .sort((first, second) =>
                new Date(first.starts_at).getTime() -
                new Date(second.starts_at).getTime()
            );
    }

    function populateBookingOptions(
        select,
        bookings,
        placeholder
    ) {
        const initial = document.createElement("option");

        initial.value = "";
        initial.textContent = placeholder;

        select.replaceChildren(initial);

        for (const booking of bookings) {
            const option = document.createElement("option");

            option.value = String(booking.id);
            option.textContent = bookingLabel(booking);

            select.append(option);
        }
    }

    function initializeInvitationPage() {
        const form = element("match-invitation-form");
        const fields = element("invitation-fields");
        const status = element("invitation-status");

        const preference = element("invitation-preference");
        const message = element("invitation-message");
        const booking = element("invitation-booking");

        const sendButton = element("send-invitation-button");

        let recipientId = null;
        let ready = false;
        let sending = false;
        let sent = false;

        message.addEventListener("input", () => {
            element("invitation-message-count").textContent =
                `${message.value.length} / 500 characters`;
        });

        async function initialize() {
            fields.disabled = true;

            try {
                const account = await getCurrentPlayer();

                const params = new URLSearchParams(
                    window.location.search
                );

                recipientId = parseId(
                    params.get("recipient_id")
                );

                if (
                    recipientId === null ||
                    recipientId === account.id
                ) {
                    showStatus(
                        status,
                        "Select a valid player from the player directory.",
                        "error"
                    );

                    return;
                }

                const profile = await requestJson(
                    `/players/${recipientId}/profile`
                );

                if (profile.player_id !== recipientId) {
                    throw new Error(
                        "Unexpected recipient response"
                    );
                }

                element(
                    "invitation-recipient-name"
                ).textContent = profile.display_name;

                const skill = labelFor(
                    SKILLS,
                    profile.skill_level,
                    "Unspecified"
                );

                const playingPreference = labelFor(
                    PREFERENCES,
                    profile.playing_preference,
                    "Unspecified"
                );

                element(
                    "invitation-recipient-preferences"
                ).textContent =
                    `${skill} · ${playingPreference}`;

                if (
                    Object.hasOwn(
                        PREFERENCES,
                        profile.playing_preference
                    )
                ) {
                    preference.value =
                        profile.playing_preference;
                }

                const bookings = await getFutureBookings();

                populateBookingOptions(
                    booking,
                    bookings,
                    "Decide on a court later"
                );

                ready = true;
                fields.disabled = false;

                showStatus(
                    status,
                    "Your invitation is ready to prepare."
                );

            } catch (error) {
                ready = false;
                handleError(error, status);
            }
        }

        form.addEventListener("submit", async event => {
            event.preventDefault();

            if (
                !ready ||
                sending ||
                sent ||
                !form.reportValidity()
            ) {
                return;
            }

            const bookingId = booking.value
                ? parseId(booking.value)
                : null;

            if (booking.value && bookingId === null) {
                showStatus(
                    status,
                    "Select a valid court booking.",
                    "error"
                );

                return;
            }

            const payload = {
                recipient_id: recipientId,
                playing_preference: preference.value,
                message: message.value.trim() || null,
                booking_id: bookingId
            };

            sending = true;
            fields.disabled = true;

            sendButton.textContent = "Sending...";

            showStatus(status, "Sending invitation...");

            try {
                const result = await writeJson(
                    "/matches/",
                    "POST",
                    payload
                );

                if (!validId(result.id)) {
                    throw new Error(
                        "Unexpected invitation response"
                    );
                }

                sent = true;

                showStatus(
                    status,
                    "Your match invitation was sent successfully.",
                    "success"
                );

                form.hidden = true;

                element(
                    "invitation-dashboard-link"
                ).hidden = false;

            } catch (error) {
                handleError(error, status);

            } finally {
                sending = false;
                fields.disabled = sent;

                sendButton.textContent =
                    "Send invitation";
            }
        });

        initialize();
    }

    function makeButton(label, handler, secondary = false) {
        const button = document.createElement("button");

        button.type = "button";

        button.className =
            "player-button " +
            (
                secondary
                    ? "player-button-secondary"
                    : "player-button-primary"
            );

        button.textContent = label;

        button.addEventListener("click", handler);

        return button;
    }

    function createBookingDetails(booking) {
        const section = document.createElement("section");

        section.className = "match-booking-details";

        section.append(
            createTextElement(
                "h3",
                "",
                "Associated court booking"
            )
        );

        section.append(
            createTextElement(
                "p",
                "match-court-name",
                booking.court_name || "Tennis court"
            )
        );

        section.append(
            createTextElement(
                "p",
                "",
                `Court ${booking.unit_number}`
            )
        );

        section.append(
            createTextElement(
                "p",
                "",
                `Starts: ${formatDateTime(booking.starts_at)}`
            )
        );

        section.append(
            createTextElement(
                "p",
                "",
                `Ends: ${formatDateTime(booking.ends_at)}`
            )
        );

        section.append(
            createTextElement(
                "p",
                "player-muted",
                `Booking status: ${booking.status}`
            )
        );

        return section;
    }

    function initializeDashboardPage() {
        const form = element("match-filter-form");
        const fields = element("match-filter-fields");

        const direction = element("match-direction");
        const pageSize = element("match-page-size");

        const previous = element("previous-match-page");
        const next = element("next-match-page");

        const results = element("match-results");

        const status = element("match-dashboard-status");
        const actionStatus = element("match-action-status");

        const summary = element("match-page-summary");

        let currentPlayerId = null;
        let ready = false;
        let loading = false;
        let mutating = false;

        let activeDirection = "all";
        let limit = 20;
        let offset = 0;
        let hasMore = false;

        function updateControls() {
            const busy = !ready || loading || mutating;

            fields.disabled = busy;

            previous.disabled =
                busy || offset === 0;

            next.disabled =
                busy ||
                !hasMore ||
                offset + limit > MAX_OFFSET;

            for (
                const control of
                results.querySelectorAll("button, select")
            ) {
                control.disabled =
                    busy ||
                    control.dataset.unavailable === "true";
            }
        }

        async function performAction(
            matchId,
            action,
            bookingId = null
        ) {
            if (
                !ready ||
                loading ||
                mutating ||
                !validId(matchId)
            ) {
                return;
            }

            const allowed = [
                "accept",
                "decline",
                "cancel",
                "booking"
            ];

            if (!allowed.includes(action)) {
                return;
            }

            if (
                action === "booking" &&
                !validId(bookingId)
            ) {
                showStatus(
                    actionStatus,
                    "Select a valid court booking.",
                    "error"
                );

                return;
            }

            const confirmations = {
                decline: "Decline this invitation?",
                cancel:
                    "Cancel this invitation or match? The underlying court booking will not be cancelled."
            };

            if (
                confirmations[action] &&
                !window.confirm(confirmations[action])
            ) {
                return;
            }

            mutating = true;

            updateControls();

            showStatus(
                actionStatus,
                "Updating your match..."
            );

            try {
                const path = `/matches/${matchId}/${action}`;

                if (action === "booking") {
                    await writeJson(
                        path,
                        "PUT",
                        { booking_id: bookingId }
                    );
                } else {
                    await writeJson(path, "POST");
                }

                const messages = {
                    accept: "Match invitation accepted.",
                    decline: "Match invitation declined.",
                    cancel: "Match cancelled successfully.",
                    booking: "Court booking associated successfully."
                };

                showStatus(
                    actionStatus,
                    messages[action],
                    "success"
                );

            } catch (error) {
                handleError(error, actionStatus);

                if (error.status === 401) {
                    ready = false;
                    return;
                }

            } finally {
                mutating = false;

                updateControls();
            }

            // Refresh after success or rejection so that
            // controls reflect the latest server state.
            await loadMatches();
        }

        function createAssociationControls(match, bookings) {
            const section = document.createElement("div");

            section.className = "match-association";

            const select = document.createElement("select");

            select.id = `match-booking-${match.id}`;

            const label = createTextElement(
                "label",
                "",
                "Associate a court booking"
            );

            label.htmlFor = select.id;

            populateBookingOptions(
                select,
                bookings,
                "Select a future booking"
            );

            const button = makeButton(
                "Associate booking",
                () => performAction(
                    match.id,
                    "booking",
                    parseId(select.value)
                ),
                true
            );

            function updateAssociationButton() {
                const unavailable =
                    parseId(select.value) === null;

                button.dataset.unavailable =
                    String(unavailable);

                updateControls();
            }

            select.addEventListener(
                "change",
                updateAssociationButton
            );

            button.dataset.unavailable = "true";

            section.append(label, select, button);

            if (bookings.length === 0) {
                select.dataset.unavailable = "true";

                section.append(
                    createTextElement(
                        "p",
                        "player-muted",
                        "No confirmed future bookings are available."
                    )
                );

                const link = document.createElement("a");

                link.href = "/web/courts";
                link.textContent = "Find a court";

                section.append(link);
            }

            return section;
        }

        function createMatchCard(match, bookings) {
            if (!validId(match.id)) {
                throw new Error("Invalid match identifier");
            }

            const isSender =
                match.sender.player_id === currentPlayerId;

            const isRecipient =
                match.recipient.player_id === currentPlayerId;

            if (!isSender && !isRecipient) {
                throw new Error("Unexpected match participant");
            }

            const other = isSender
                ? match.recipient
                : match.sender;

            const card = document.createElement("article");

            card.className = "match-card";

            const header = document.createElement("div");

            header.className = "match-card-header";

            header.append(
                createTextElement(
                    "h2",
                    "match-player-name",
                    other.display_name
                )
            );

            const knownStatus = Object.hasOwn(
                STATUS_LABELS,
                match.status
            );

            const badge = createTextElement(
                "span",
                "match-status match-status-" +
                    (
                        knownStatus
                            ? match.status
                            : "unknown"
                    ),
                labelFor(
                    STATUS_LABELS,
                    match.status,
                    "Unknown"
                )
            );

            header.append(badge);

            card.append(header);

            card.append(
                createTextElement(
                    "p",
                    "player-muted",
                    isSender
                        ? "Outgoing invitation"
                        : "Incoming invitation"
                )
            );

            card.append(
                createTextElement(
                    "p",
                    "match-preference",
                    labelFor(
                        PREFERENCES,
                        match.playing_preference,
                        "Unspecified"
                    )
                )
            );

            card.append(
                createTextElement(
                    "p",
                    "match-message",
                    match.message || "No invitation message."
                )
            );

            card.append(
                createTextElement(
                    "p",
                    "player-muted",
                    `Created: ${formatDateTime(match.created_at)}`
                )
            );

            if (match.booking) {
                card.append(
                    createBookingDetails(match.booking)
                );
            } else {
                card.append(
                    createTextElement(
                        "p",
                        "match-unscheduled",
                        "No court booking associated."
                    )
                );
            }

            const terminalTimestamps = {
                declined: match.responded_at,
                cancelled: match.cancelled_at,
                completed: match.completed_at,
                expired: match.expired_at
            };

            if (
                Object.hasOwn(
                    terminalTimestamps,
                    match.status
                ) &&
                terminalTimestamps[match.status]
            ) {
                card.append(
                    createTextElement(
                        "p",
                        "player-muted",
                        `Status time: ${formatDateTime(
                            terminalTimestamps[match.status]
                        )}`
                    )
                );
            }

            const actions = document.createElement("div");

            actions.className = "player-actions";

            if (match.status === "pending") {
                if (isRecipient) {
                    actions.append(
                        makeButton(
                            "Accept",
                            () => performAction(
                                match.id,
                                "accept"
                            )
                        ),
                        makeButton(
                            "Decline",
                            () => performAction(
                                match.id,
                                "decline"
                            ),
                            true
                        )
                    );
                }

                if (isSender) {
                    actions.append(
                        makeButton(
                            "Withdraw invitation",
                            () => performAction(
                                match.id,
                                "cancel"
                            ),
                            true
                        )
                    );
                }
            }

            if (match.status === "accepted") {
                actions.append(
                    makeButton(
                        "Cancel match",
                        () => performAction(
                            match.id,
                            "cancel"
                        ),
                        true
                    )
                );
            }

            if (actions.childElementCount > 0) {
                card.append(actions);
            }

            if (
                isSender &&
                ACTIVE_STATUSES.has(match.status) &&
                !match.booking
            ) {
                card.append(
                    createAssociationControls(
                        match,
                        bookings
                    )
                );
            }

            return card;
        }

        async function loadMatches() {
            if (!ready || loading || mutating) {
                return;
            }

            loading = true;
            hasMore = false;

            results.replaceChildren();

            results.setAttribute("aria-busy", "true");

            updateControls();

            showStatus(status, "Loading matches...");

            try {
                const params = new URLSearchParams({
                    direction: activeDirection,
                    limit: String(limit),
                    offset: String(offset)
                });

                const data = await requestJson(
                    `/matches/me?${params.toString()}`
                );

                if (
                    !Array.isArray(data.items) ||
                    !Number.isInteger(data.total) ||
                    data.total < 0
                ) {
                    throw new Error(
                        "Invalid match history response"
                    );
                }

                const needsBookings = data.items.some(
                    match =>
                        match.sender.player_id === currentPlayerId &&
                        ACTIVE_STATUSES.has(match.status) &&
                        !match.booking
                );

                const bookings = needsBookings
                    ? await getFutureBookings()
                    : [];

                const fragment =
                    document.createDocumentFragment();

                for (const match of data.items) {
                    fragment.append(
                        createMatchCard(match, bookings)
                    );
                }

                results.replaceChildren(fragment);

                hasMore = data.has_more === true;

                summary.textContent =
                    `Page ${Math.floor(offset / limit) + 1}`;

                if (data.items.length === 0) {
                    showStatus(
                        status,
                        "No matches found for this filter."
                    );
                } else {
                    showStatus(
                        status,
                        `Showing ${offset + 1}-` +
                        `${offset + data.items.length} ` +
                        `of ${data.total} matches.`,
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

        form.addEventListener("submit", event => {
            event.preventDefault();

            if (!ready || loading || mutating) {
                return;
            }

            activeDirection = [
                "all",
                "incoming",
                "outgoing"
            ].includes(direction.value)
                ? direction.value
                : "all";

            const requestedLimit = Number(pageSize.value);

            limit = [10, 20, 50].includes(requestedLimit)
                ? requestedLimit
                : 20;

            offset = 0;

            hideStatus(actionStatus);

            loadMatches();
        });

        element("refresh-matches").addEventListener(
            "click",
            () => {
                if (!loading && !mutating) {
                    hideStatus(actionStatus);
                    loadMatches();
                }
            }
        );

        previous.addEventListener("click", () => {
            if (
                ready &&
                !loading &&
                !mutating &&
                offset > 0
            ) {
                offset = Math.max(0, offset - limit);

                hideStatus(actionStatus);

                loadMatches();
            }
        });

        next.addEventListener("click", () => {
            if (
                ready &&
                !loading &&
                !mutating &&
                hasMore &&
                offset + limit <= MAX_OFFSET
            ) {
                offset += limit;

                hideStatus(actionStatus);

                loadMatches();
            }
        });

        async function initialize() {
            updateControls();

            try {
                const account = await getCurrentPlayer();

                currentPlayerId = account.id;

                ready = true;

                await loadMatches();

            } catch (error) {
                ready = false;

                handleError(error, status);

                results.setAttribute("aria-busy", "false");

                updateControls();
            }
        }

        initialize();
    }

    if (element("match-invitation-page")) {
        initializeInvitationPage();
    }

    if (element("match-dashboard-page")) {
        initializeDashboardPage();
    }
})();