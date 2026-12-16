"use strict";

(() => {
    const TIMEZONE = "America/New_York";
    const MAX_FUTURE_BOOKINGS = 3;
    const BOOKING_MINUTES = 60;
    const ADVANCE_DAYS = 7;

    const $ = (id) => document.getElementById(id);

    const timeFormatter = new Intl.DateTimeFormat(
        "en-US",
        {
            timeZone: TIMEZONE,
            hour: "numeric",
            minute: "2-digit",
            hour12: true,
        }
    );

    const dateFormatter = new Intl.DateTimeFormat(
        "en-US",
        {
            timeZone: TIMEZONE,
            weekday: "short",
            month: "long",
            day: "numeric",
            year: "numeric",
        }
    );

    function showMessage(id, message) {
        const element = $(id);

        if (element) {
            element.textContent = message;
        }
    }

    function makeElement(tag, text, className) {
        const element = document.createElement(tag);

        if (text !== undefined) {
            element.textContent = text;
        }

        if (className) {
            element.className = className;
        }

        return element;
    }

    function easternDate() {
        const parts = new Intl.DateTimeFormat(
            "en-US",
            {
                timeZone: TIMEZONE,
                year: "numeric",
                month: "2-digit",
                day: "2-digit",
            }
        ).formatToParts(new Date());

        const values = Object.fromEntries(
            parts.map(
                (part) => [part.type, part.value]
            )
        );

        return (
            `${values.year}-${values.month}-${values.day}`
        );
    }

    function addCalendarDays(value, days) {
        const date = new Date(
            `${value}T12:00:00Z`
        );

        date.setUTCDate(
            date.getUTCDate() + days
        );

        return date.toISOString().slice(0, 10);
    }

    function formatTime(value) {
        return timeFormatter.format(
            new Date(value)
        );
    }

    function formatDate(value) {
        return dateFormatter.format(
            new Date(value)
        );
    }

    function formatRange(start, end) {
        return (
            `${formatTime(start)} – ${formatTime(end)}`
        );
    }

    async function apiRequest(path, options = {}) {
        return fetch(path, {
            ...options,
            credentials: "same-origin",
            cache: "no-store",
            redirect: "error",
            headers: {
                Accept: "application/json",
                ...(options.headers || {}),
            },
        });
    }

    async function getAccount() {
        const response = await apiRequest(
            "/auth/me"
        );

        if (response.status === 401) {
            return null;
        }

        if (!response.ok) {
            throw new Error(
                "Account request failed"
            );
        }

        return response.json();
    }

    async function getCsrfToken() {
        const response = await apiRequest(
            "/auth/csrf"
        );

        if (response.status === 401) {
            return null;
        }

        if (!response.ok) {
            throw new Error(
                "CSRF request failed"
            );
        }

        const data = await response.json();

        if (
            typeof data.csrf_token !== "string" ||
            !data.csrf_token
        ) {
            throw new Error(
                "Invalid CSRF response"
            );
        }

        return data.csrf_token;
    }


    async function bookingError(response) {
        if (response.status === 401) {
            return "Your session has expired. Please log in.";
        }

        if (response.status === 403) {
            return "This booking operation is not authorized.";
        }

        if (response.status === 404) {
            return "The requested court or booking was not found.";
        }

        if (response.status === 409) {
            let detail = "";

            try {
                const data = await response.json();

                if (typeof data.detail === "string") {
                    detail = data.detail.trim().toLowerCase();
                }
            } catch {
                // Use a generic conflict message.
            }

            if (
                detail.includes("maximum future") ||
                detail.includes("booking limit")
            ) {
                return (
                    "You have reached the maximum of " +
                    "three future bookings."
                );
            }

            if (
                detail.includes(
                    "player already has an overlapping accepted match"
                )
            ) {
                return (
                    "You already have an accepted tennis match " +
                    "during this time. Choose a different time " +
                    "or cancel the existing match."
                );
            }

            if (detail.includes("player already")) {
                return (
                    "You already have an overlapping booking."
                );
            }

            if (detail.includes("court unit already")) {
                return (
                    "This court time is no longer available."
                );
            }

            return (
                "The booking conflicts with the current " +
                "schedule or booking policy."
            );
        }

        if (response.status === 422) {
            return "The selected booking time is not valid.";
        }

        return "The booking operation could not be completed.";
    }


    function initializeSchedule() {
        const page = $("schedule-page");

        if (!page) {
            return;
        }

        const courtId = Number(
            page.dataset.courtId
        );

        if (
            !Number.isSafeInteger(courtId) ||
            courtId < 1
        ) {
            showMessage(
                "schedule-message",
                "Invalid court identifier."
            );

            return;
        }

        const dateInput = $("schedule-date");
        const unitSelect = $("schedule-unit");
        const refreshButton = $("refresh-schedule");
        const confirmButton = $("confirm-booking");
        const slotContainer = $("schedule-slots");

        let account = null;
        let schedule = null;
        let selectedStart = null;
        let loading = false;
        let submitting = false;
        let requestVersion = 0;

        function selectedUnit() {
            if (!schedule) {
                return null;
            }

            return schedule.units.find(
                (unit) =>
                    String(unit.court_unit_id ?? unit.id)
                    === unitSelect.value
            ) || null;
        }

        function unitIdentifier(unit) {
            return unit.court_unit_id ?? unit.id;
        }

        function updateControls() {
            dateInput.disabled = submitting;

            unitSelect.disabled = (
                loading ||
                submitting ||
                !schedule ||
                schedule.units.length === 0
            );

            refreshButton.disabled = (
                loading || submitting
            );

            confirmButton.disabled = (
                !account ||
                !selectedStart ||
                loading ||
                submitting
            );

            $("schedule-login-notice").hidden = (
                Boolean(account)
            );
        }

        function updateSummary() {
            const unit = selectedUnit();

            showMessage(
                "selected-court",
                unit
                    ? `Court ${unit.unit_number}`
                    : "Not selected"
            );

            showMessage(
                "selected-date",
                dateInput.value || "Not selected"
            );

            if (!selectedStart) {
                showMessage(
                    "selected-time",
                    "Not selected"
                );
            } else {
                const end = new Date(
                    new Date(selectedStart).getTime()
                    + BOOKING_MINUTES * 60000
                );

                showMessage(
                    "selected-time",
                    formatRange(selectedStart, end)
                );
            }

            updateControls();
        }

        function renderSlots() {
            slotContainer.replaceChildren();

            const unit = selectedUnit();

            if (!unit) {
                updateSummary();
                return;
            }

            if (!unit.enabled) {
                showMessage(
                    "schedule-message",
                    "This court is currently unavailable."
                );

                updateSummary();
                return;
            }

            // The API determines which slots are available.
            // Map their Eastern wall-clock times to the
            // original timezone-aware timestamps.
            const available = new Map();

            const clockFormatter =
                new Intl.DateTimeFormat(
                    "en-GB",
                    {
                        timeZone: TIMEZONE,
                        hour: "2-digit",
                        minute: "2-digit",
                        hourCycle: "h23",
                    }
                );

            for (const start of unit.available_starts) {
                available.set(
                    clockFormatter.format(
                        new Date(start)
                    ),
                    start
                );
            }

            // Display the full 05:00-19:00 start grid.
            // Never generate a booking timestamp from
            // an unavailable slot.
            for (
                let minute = 300;
                minute <= 1140;
                minute += 30
            ) {
                const hour = Math.floor(
                    minute / 60
                );

                const minutes = minute % 60;

                const key = (
                    `${String(hour).padStart(2, "0")}:` +
                    `${String(minutes).padStart(2, "0")}`
                );

                const start = available.get(key);

                const label = (
                    `${hour % 12 || 12}:` +
                    `${String(minutes).padStart(2, "0")} ` +
                    `${hour >= 12 ? "PM" : "AM"}`
                );

                const button = makeElement(
                    "button",
                    undefined,
                    "schedule-slot"
                );

                button.type = "button";

                button.append(
                    makeElement("strong", label)
                );

                button.append(
                    makeElement(
                        "span",
                        start
                            ? "Available"
                            : "Unavailable"
                    )
                );

                button.disabled = (
                    !start || loading || submitting
                );

                button.setAttribute(
                    "aria-pressed",
                    String(
                        Boolean(start) &&
                        start === selectedStart
                    )
                );

                if (!start) {
                    button.classList.add(
                        "slot-unavailable"
                    );
                }

                if (
                    start &&
                    start === selectedStart
                ) {
                    button.classList.add(
                        "slot-selected"
                    );
                }

                if (start) {
                    button.addEventListener(
                        "click",
                        () => {
                            selectedStart = start;
                            showMessage(
                                "booking-message",
                                ""
                            );
                            renderSlots();
                        }
                    );
                }

                slotContainer.append(button);
            }

            showMessage(
                "schedule-message",
                `${available.size} available start times.`
            );

            updateSummary();
        }

        function renderUnits(preferredUnit) {
            unitSelect.replaceChildren();

            for (const unit of schedule.units) {
                const id = unitIdentifier(unit);

                const option = makeElement(
                    "option",
                    `Court ${unit.unit_number}` +
                    (unit.enabled ? "" : " (unavailable)")
                );

                option.value = String(id);

                unitSelect.append(option);
            }

            const previousExists =
                schedule.units.some(
                    (unit) =>
                        String(unitIdentifier(unit))
                        === preferredUnit
                );

            if (previousExists) {
                unitSelect.value = preferredUnit;
            } else {
                const firstEnabled =
                    schedule.units.find(
                        (unit) => unit.enabled
                    );

                if (firstEnabled) {
                    unitSelect.value = String(
                        unitIdentifier(firstEnabled)
                    );
                }
            }
        }

        async function loadSchedule() {
            const version = ++requestVersion;
            const requestedDate = dateInput.value;
            const previousUnit = unitSelect.value;

            selectedStart = null;
            schedule = null;
            loading = true;

            slotContainer.replaceChildren();

            showMessage(
                "schedule-message",
                "Loading schedule..."
            );

            updateSummary();

            try {
                const response = await apiRequest(
                    `/courts/${courtId}/schedule?date=` +
                    encodeURIComponent(requestedDate)
                );

                if (version !== requestVersion) {
                    return;
                }

                if (!response.ok) {
                    throw new Error(
                        "Schedule request failed"
                    );
                }

                const data = await response.json();

                if (version !== requestVersion) {
                    return;
                }

                if (
                    data.timezone !== TIMEZONE ||
                    !Array.isArray(data.units)
                ) {
                    throw new Error(
                        "Unexpected schedule response"
                    );
                }

                schedule = data;

                renderUnits(previousUnit);

                if (schedule.units.length === 0) {
                    showMessage(
                        "schedule-message",
                        "No individual courts are configured."
                    );
                }

            } catch {
                if (version === requestVersion) {
                    schedule = null;

                    unitSelect.replaceChildren();

                    showMessage(
                        "schedule-message",
                        "Unable to load the schedule."
                    );
                }

            } finally {
                if (version === requestVersion) {
                    loading = false;

                    if (schedule?.units.length) {
                        renderSlots();
                    } else {
                        updateSummary();
                    }
                }
            }
        }

        async function refreshAccount() {
            try {
                account = await getAccount();
            } catch {
                account = null;
            }

            updateControls();
        }

        async function submitBooking() {
            if (
                submitting ||
                loading ||
                !account ||
                !selectedStart
            ) {
                return;
            }

            const unit = selectedUnit();

            if (!unit || !unit.enabled) {
                return;
            }

            const start = selectedStart;
            const unitId = Number(
                unitIdentifier(unit)
            );

            if (
                !Number.isSafeInteger(unitId) ||
                unitId < 1 ||
                !unit.available_starts.includes(start)
            ) {
                return;
            }

            submitting = true;

            renderSlots();

            showMessage(
                "booking-message",
                "Submitting booking..."
            );

            try {
                const csrf = await getCsrfToken();

                if (!csrf) {
                    account = null;

                    showMessage(
                        "booking-message",
                        "Please log in again."
                    );

                    return;
                }

                const response = await apiRequest(
                    "/bookings/",
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                            "X-CSRF-Token": csrf,
                        },
                        body: JSON.stringify({
                            court_unit_id: unitId,
                            starts_at: start,
                        }),
                    }
                );

                if (response.status === 201) {
                    showMessage(
                        "booking-message",
                        "Booking confirmed. View My bookings " +
                        "to manage your session."
                    );

                    selectedStart = null;

                } else {
                    showMessage(
                        "booking-message",
                        await bookingError(response)
                    );

                    if (response.status === 401) {
                        account = null;
                    }
                }

            } catch {
                showMessage(
                    "booking-message",
                    "The booking result could not be verified. " +
                    "Check My bookings before trying again."
                );

            } finally {
                submitting = false;

                await loadSchedule();
            }
        }

        dateInput.min = easternDate();

        dateInput.max = addCalendarDays(
            dateInput.min,
            ADVANCE_DAYS
        );

        dateInput.value = dateInput.min;

        dateInput.addEventListener(
            "change",
            () => {
                if (
                    !dateInput.value ||
                    !dateInput.checkValidity()
                ) {
                    dateInput.value = easternDate();
                }

                showMessage(
                    "booking-message",
                    ""
                );

                loadSchedule();
            }
        );

        unitSelect.addEventListener(
            "change",
            () => {
                selectedStart = null;
                showMessage(
                    "booking-message",
                    ""
                );
                renderSlots();
            }
        );

        refreshButton.addEventListener(
            "click",
            loadSchedule
        );

        confirmButton.addEventListener(
            "click",
            submitBooking
        );

        window.addEventListener(
            "pageshow",
            async () => {
                await refreshAccount();
                await loadSchedule();
            }
        );
    }

    function initializeDashboard() {
        if (!$("bookings-page")) {
            return;
        }

        const upcoming = $("upcoming-bookings");
        const history = $("booking-history");
        const refreshButton = $("refresh-bookings");

        let loading = false;
        let cancelling = false;
        let courtDirectory = null;

        function clearPrivateInformation() {
            upcoming.replaceChildren();
            history.replaceChildren();

            showMessage(
                "future-booking-count",
                "--"
            );

            showMessage(
                "remaining-booking-count",
                "--"
            );
        }

        async function loadCourtDirectory() {
            if (courtDirectory) {
                return courtDirectory;
            }

            const response = await apiRequest(
                "/courts/"
            );

            if (!response.ok) {
                throw new Error(
                    "Court directory unavailable"
                );
            }

            const courts = await response.json();

            if (!Array.isArray(courts)) {
                throw new Error(
                    "Invalid court directory"
                );
            }

            courtDirectory = courts;

            return courts;
        }

        async function resolveCourtLabels(bookings) {
            const labels = new Map();

            const needed = new Set(
                bookings.map(
                    (booking) => booking.court_unit_id
                )
            );

            if (needed.size === 0) {
                return labels;
            }

            const courts = await loadCourtDirectory();

            // Limit simultaneous requests to avoid
            // overwhelming the local database pool.
            const batchSize = 4;

            for (
                let index = 0;
                index < courts.length && needed.size;
                index += batchSize
            ) {
                const batch = courts.slice(
                    index,
                    index + batchSize
                );

                await Promise.all(
                    batch.map(async (court) => {
                        try {
                            const response =
                                await apiRequest(
                                    `/courts/${court.id}/units`
                                );

                            if (!response.ok) {
                                return;
                            }

                            const units =
                                await response.json();

                            for (const unit of units) {
                                if (!needed.has(unit.id)) {
                                    continue;
                                }

                                labels.set(
                                    unit.id,
                                    {
                                        courtId: court.id,
                                        name: court.name,
                                        number: unit.unit_number,
                                    }
                                );

                                needed.delete(unit.id);
                            }
                        } catch {
                            // Preserve booking visibility
                            // if court labels cannot load.
                        }
                    })
                );
            }

            return labels;
        }

        function renderBooking(
            booking,
            labels,
            canCancel
        ) {
            const card = makeElement(
                "article",
                undefined,
                "booking-card"
            );

            const label = labels.get(
                booking.court_unit_id
            );

            const title = label
                ? label.name
                : `Court unit ${booking.court_unit_id}`;

            card.append(
                makeElement("h3", title)
            );

            if (label) {
                card.append(
                    makeElement(
                        "p",
                        `Court ${label.number}`
                    )
                );
            }

            card.append(
                makeElement(
                    "p",
                    formatDate(booking.starts_at)
                )
            );

            card.append(
                makeElement(
                    "p",
                    formatRange(
                        booking.starts_at,
                        booking.ends_at
                    ) + " Eastern Time"
                )
            );

            const status = booking.status === "cancelled"
                ? "Cancelled"
                : booking.status === "confirmed"
                    ? "Confirmed"
                    : "Unknown";

            card.append(
                makeElement(
                    "p",
                    status,
                    booking.status === "confirmed"
                        ? "booking-status-confirmed"
                        : "booking-status-other"
                )
            );

            if (label) {
                const link = makeElement(
                    "a",
                    "View court schedule"
                );

                link.href = (
                    `/web/courts/${label.courtId}/schedule`
                );

                card.append(link);
            }

            if (canCancel) {
                const button = makeElement(
                    "button",
                    "Cancel booking",
                    "cancel-booking-button"
                );

                button.type = "button";

                button.addEventListener(
                    "click",
                    () => cancelBooking(booking.id)
                );

                card.append(button);
            }

            return card;
        }

        async function loadBookings() {
            if (loading || cancelling) {
                return;
            }

            loading = true;
            refreshButton.disabled = true;

            clearPrivateInformation();

            showMessage(
                "dashboard-message",
                "Loading your bookings..."
            );

            try {
                const initialAccount = await getAccount();

                if (!initialAccount) {
                    clearPrivateInformation();

                    window.location.replace(
                        "/web/login"
                    );

                    return;
                }
                const response = await apiRequest(
                    "/bookings/me"
                );

                if (response.status === 401) {
                    window.location.replace(
                        "/web/login"
                    );

                    return;
                }

                if (!response.ok) {
                    throw new Error(
                        "Booking request failed"
                    );
                }

                const bookings = await response.json();

                if (!Array.isArray(bookings)) {
                    throw new Error(
                        "Unexpected booking response"
                    );
                }

                let labels = new Map();

                try {
                    labels = await resolveCourtLabels(
                        bookings
                    );
                } catch {
                    // Booking records remain usable
                    // without facility display labels.
                }

                const now = Date.now();

                const future = bookings.filter(
                    (booking) =>
                        booking.status === "confirmed" &&
                        new Date(
                            booking.starts_at
                        ).getTime() > now
                );

                const previous = bookings.filter(
                    (booking) =>
                        !future.includes(booking)
                );

                future.sort(
                    (a, b) =>
                        new Date(a.starts_at)
                        - new Date(b.starts_at)
                );

                previous.sort(
                    (a, b) =>
                        new Date(b.starts_at)
                        - new Date(a.starts_at)
                );

                const account = await getAccount();

                if (!account) {
                    clearPrivateInformation();

                    window.location.replace(
                        "/web/login"
                    );

                    return;
                }

                if (account.id !== initialAccount.id) {
                    clearPrivateInformation();

                    showMessage(
                        "dashboard-message",
                        "Your account has changed. Refresh your bookings."
                    );

                    return;
                }

                showMessage(
                    "future-booking-count",
                    String(future.length)
                );

                showMessage(
                    "remaining-booking-count",
                    String(
                        Math.max(
                            0,
                            MAX_FUTURE_BOOKINGS
                            - future.length
                        )
                    )
                );

                for (const booking of future) {
                    upcoming.append(
                        renderBooking(
                            booking,
                            labels,
                            true
                        )
                    );
                }

                for (const booking of previous) {
                    history.append(
                        renderBooking(
                            booking,
                            labels,
                            false
                        )
                    );
                }

                if (!future.length) {
                    upcoming.append(
                        makeElement(
                            "p",
                            "You have no upcoming bookings."
                        )
                    );
                }

                if (!previous.length) {
                    history.append(
                        makeElement(
                            "p",
                            "You have no booking history."
                        )
                    );
                }

                showMessage(
                    "dashboard-message",
                    ""
                );

            } catch {
                clearPrivateInformation();

                showMessage(
                    "dashboard-message",
                    "Unable to load your bookings."
                );

            } finally {
                loading = false;
                refreshButton.disabled = false;
            }
        }

        async function cancelBooking(bookingId) {
            if (
                loading ||
                cancelling ||
                !Number.isSafeInteger(bookingId) ||
                bookingId < 1
            ) {
                return;
            }

            if (
                !window.confirm(
                    "Cancel this community booking?"
                )
            ) {
                return;
            }

            cancelling = true;
            refreshButton.disabled = true;

            for (
                const button of document.querySelectorAll(
                    ".cancel-booking-button"
                )
            ) {
                button.disabled = true;
            }

            let message = "";

            try {
                const csrf = await getCsrfToken();

                if (!csrf) {
                    clearPrivateInformation();

                    window.location.replace(
                        "/web/login"
                    );

                    return;
                }

                const response = await apiRequest(
                    `/bookings/${bookingId}`,
                    {
                        method: "DELETE",
                        headers: {
                            "X-CSRF-Token": csrf,
                        },
                    }
                );

                if (response.status === 200) {
                    message = "Booking cancelled.";

                } else if (response.status === 401) {
                    clearPrivateInformation();

                    window.location.replace(
                        "/web/login"
                    );

                    return;

                } else {
                    message = await bookingError(
                        response
                    );
                }

            } catch {
                message = (
                    "The cancellation result could not " +
                    "be verified. Refresh your bookings."
                );

            } finally {
                cancelling = false;

                await loadBookings();

                if (message) {
                    showMessage(
                        "dashboard-message",
                        message
                    );
                }
            }
        }

        refreshButton.addEventListener(
            "click",
            loadBookings
        );

        window.addEventListener(
            "pagehide",
            clearPrivateInformation
        );

        window.addEventListener(
            "pageshow",
            loadBookings
        );
    }

    initializeSchedule();
    initializeDashboard();
})();