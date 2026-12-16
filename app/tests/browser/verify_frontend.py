"""Browser behavior verification for DC Tennis Connect.

Run against the local development server using the
separate Playwright testing environment.

API responses are intercepted for deterministic frontend
testing. No database writes are performed by this script.
"""

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright


BASE_URL = "http://127.0.0.1:8000"

NOW = datetime.now(timezone.utc)

ACCOUNT = {
    "id": 101,
    "display_name": "Browser Test Player",
    "email": "browser-test@example.test",
    "is_active": True,
}

PROFILE = {
    "player_id": 101,
    "skill_level": "intermediate",
    "playing_preference": "singles",
    "availability_description": "Weekend mornings",
    "bio": "Fictional browser test profile",
    "discoverable": False,
}

OTHER_PLAYER = {
    "player_id": 202,
    "display_name": "Fictional Partner",
    "skill_level": "beginner",
    "playing_preference": "practice",
    "availability_description": "Weekday evenings",
    "bio": "<b>Safe biography test</b>",
}


def fulfill(route, data, status=200):
    route.fulfill(
        status=status,
        json=data,
        headers={"Cache-Control": "no-store"},
    )


def mock_auth(page):
    page.route(
        "**/auth/me",
        lambda route: fulfill(route, ACCOUNT),
    )

    page.route(
        "**/auth/csrf",
        lambda route: fulfill(
            route,
            {"csrf_token": "fictional-browser-test-token"},
        ),
    )


def prevent_unmocked_writes(page):
    """Prevent test actions from reaching real write endpoints."""

    def guard(route):
        if route.request.method not in (
            "GET",
            "HEAD",
            "OPTIONS",
        ):
            route.abort()
        else:
            route.continue_()

    # Register this first. More specific mocks take precedence.
    page.route("**/*", guard)


def test_anonymous_redirect(page):
    page.route(
        "**/auth/me",
        lambda route: fulfill(
            route,
            {"detail": "Authentication required"},
            status=401,
        ),
    )

    page.goto(f"{BASE_URL}/web/matches")

    page.wait_for_url("**/web/login")

    print("PASS: Anonymous frontend redirect")


def test_profile_privacy(page):
    mock_auth(page)

    saved = []

    def profile_handler(route):
        if route.request.method == "PUT":
            payload = route.request.post_data_json

            assert (
                route.request.headers.get("x-csrf-token")
                == "fictional-browser-test-token"
            )

            assert "player_id" not in payload

            saved.append(payload)

            fulfill(
                route,
                {
                    **PROFILE,
                    **payload,
                },
            )
        else:
            fulfill(route, PROFILE)

    page.route(
        "**/players/me/profile",
        profile_handler,
    )

    page.goto(f"{BASE_URL}/web/profile")

    visibility = page.locator("#profile-discoverable")

    expect(visibility).to_be_enabled()
    expect(visibility).not_to_be_checked()

    visibility.check()

    page.locator("#player-bio").fill(
        "Updated fictional biography"
    )

    page.locator("#save-profile-button").click()

    expect(
        page.locator("#profile-status")
    ).to_contain_text("saved successfully")

    assert len(saved) == 1
    assert saved[0]["discoverable"] is True

    print("PASS: Profile editing and privacy submission")


def test_discovery_filters_and_pagination(page):
    mock_auth(page)

    requests = []

    def discovery_handler(route):
        query = parse_qs(
            urlparse(route.request.url).query
        )

        offset = int(query.get("offset", ["0"])[0])
        limit = int(query.get("limit", ["20"])[0])

        requests.append(query)

        players = [
            {
                **OTHER_PLAYER,
                "player_id": 202 + index,
                "display_name": f"Fictional Player {index + 1}",
            }
            for index in range(23)
        ]

        if query.get("skill_level") == ["advanced"]:
            players = []

        total = len(players)

        fulfill(
            route,
            {
                "items": players[offset:offset + limit],
                "total": total,
                "limit": limit,
                "offset": offset,
                "has_more": offset + limit < total,
            },
        )

    page.route(
        "**/players/discover?*",
        discovery_handler,
    )

    page.goto(f"{BASE_URL}/web/players")

    expect(
        page.locator(".player-card")
    ).to_have_count(20)

    expect(
        page.locator(".player-card-bio").first
    ).to_have_text("<b>Safe biography test</b>")

    expect(
        page.locator(".player-card-bio b")
    ).to_have_count(0)

    page.locator("#player-page-size").select_option("10")

    page.get_by_role(
        "button",
        name="Apply filters",
    ).click()

    expect(
        page.locator(".player-card")
    ).to_have_count(10)

    page.locator("#next-player-page").click()

    expect(
        page.locator("#player-page-summary")
    ).to_have_text("Page 2")

    page.locator("#next-player-page").click()

    expect(
        page.locator(".player-card")
    ).to_have_count(3)

    expect(
        page.locator("#next-player-page")
    ).to_be_disabled()

    page.locator("#previous-player-page").click()

    expect(
        page.locator("#player-page-summary")
    ).to_have_text("Page 2")

    page.locator("#filter-skill").select_option(
        "advanced"
    )

    page.get_by_role(
        "button",
        name="Apply filters",
    ).click()

    expect(
        page.locator("#discovery-status")
    ).to_contain_text("No matching players")

    expect(
        page.locator("#player-page-summary")
    ).to_have_text("Page 1")

    assert requests[-1]["offset"] == ["0"]

    print("PASS: Discovery filters, pagination and safe text")


def test_invitation_submission(page):
    mock_auth(page)

    page.route(
        "**/players/202/profile",
        lambda route: fulfill(route, OTHER_PLAYER),
    )

    page.route(
        "**/bookings/me",
        lambda route: fulfill(route, []),
    )

    submitted = []

    def invitation_handler(route):
        assert route.request.method == "POST"

        assert (
            route.request.headers.get("x-csrf-token")
            == "fictional-browser-test-token"
        )

        payload = route.request.post_data_json

        submitted.append(payload)

        fulfill(
            route,
            {
                "id": 501,
                "status": "pending",
            },
            status=201,
        )

    page.route(
        "**/matches/",
        invitation_handler,
    )

    page.goto(
        f"{BASE_URL}/web/matches/invite?recipient_id=202"
    )

    expect(
        page.locator("#invitation-fields")
    ).to_be_enabled()

    expect(
        page.locator("#invitation-recipient-name")
    ).to_have_text("Fictional Partner")

    page.locator("#invitation-message").fill(
        "Browser invitation test"
    )

    page.locator("#send-invitation-button").click()

    expect(
        page.locator("#invitation-status")
    ).to_contain_text("sent successfully")

    expect(
        page.locator("#invitation-dashboard-link")
    ).to_be_visible()

    assert len(submitted) == 1

    assert submitted[0]["recipient_id"] == 202
    assert submitted[0]["booking_id"] is None
    assert "sender_id" not in submitted[0]

    print("PASS: Invitation submission and CSRF header")


def make_match(
    match_id,
    status,
    *,
    incoming=True,
):
    current = {
        "player_id": 101,
        "display_name": "Browser Test Player",
    }

    other = {
        "player_id": 202,
        "display_name": "Fictional Partner",
    }

    return {
        "id": match_id,
        "sender": other if incoming else current,
        "recipient": current if incoming else other,
        "playing_preference": "practice",
        "message": "<b>Safe match message</b>",
        "status": status,
        "booking": None,
        "created_at": (
            NOW - timedelta(days=8)
        ).isoformat(),
        "updated_at": NOW.isoformat(),
        "responded_at": (
            NOW.isoformat()
            if status in (
                "accepted",
                "declined",
                "completed",
            )
            else None
        ),
        "cancelled_at": (
            NOW.isoformat()
            if status == "cancelled"
            else None
        ),
        "completed_at": (
            NOW.isoformat()
            if status == "completed"
            else None
        ),
        "expired_at": (
            NOW.isoformat()
            if status == "expired"
            else None
        ),
    }


def test_match_acceptance(page):
    mock_auth(page)

    match = make_match(601, "pending")

    actions = []

    def list_handler(route):
        fulfill(
            route,
            {
                "items": [match],
                "total": 1,
                "limit": 20,
                "offset": 0,
                "has_more": False,
            },
        )

    def accept_handler(route):
        assert route.request.method == "POST"

        assert (
            route.request.headers.get("x-csrf-token")
            == "fictional-browser-test-token"
        )

        actions.append("accept")

        match["status"] = "accepted"
        match["responded_at"] = NOW.isoformat()

        fulfill(route, match)

    page.route("**/matches/me?*", list_handler)

    page.route(
        "**/matches/601/accept",
        accept_handler,
    )

    page.goto(f"{BASE_URL}/web/matches")

    page.get_by_role(
        "button",
        name="Accept",
        exact=True,
    ).click()

    expect(
        page.locator("#match-action-status")
    ).to_contain_text("accepted")

    expect(
        page.locator(".match-status")
    ).to_have_text("Accepted")

    expect(
        page.get_by_role(
            "button",
            name="Accept",
            exact=True,
        )
    ).to_have_count(0)

    expect(
        page.get_by_role(
            "button",
            name="Cancel match",
        )
    ).to_be_visible()

    assert actions == ["accept"]

    print("PASS: Match acceptance and dashboard refresh")


def test_match_lifecycle(page):
    mock_auth(page)

    statuses = (
        "pending",
        "accepted",
        "declined",
        "cancelled",
        "completed",
        "expired",
    )

    matches = [
        make_match(
            701 + index,
            status,
        )
        for index, status in enumerate(statuses)
    ]

    completed = matches[4]

    completed["booking"] = {
        "booking_id": 801,
        "court_id": 901,
        "court_name": "Fictional Tennis Facility",
        "court_unit_id": 902,
        "unit_number": 1,
        "starts_at": (
            NOW - timedelta(hours=2)
        ).isoformat(),
        "ends_at": (
            NOW - timedelta(hours=1)
        ).isoformat(),
        "status": "confirmed",
    }

    page.route(
        "**/matches/me?*",
        lambda route: fulfill(
            route,
            {
                "items": matches,
                "total": len(matches),
                "limit": 20,
                "offset": 0,
                "has_more": False,
            },
        ),
    )

    page.goto(f"{BASE_URL}/web/matches")

    expect(
        page.locator(".match-card")
    ).to_have_count(6)

    for status in statuses:
        card = page.locator(".match-card").filter(
            has=page.locator(
                f".match-status-{status}"
            )
        )

        expect(card).to_have_count(1)

        expect(
            card.locator(".match-status")
        ).to_have_text(status.capitalize())

        if status in (
            "declined",
            "cancelled",
            "completed",
            "expired",
        ):
            expect(
                card.locator("button, select")
            ).to_have_count(0)

    expect(
        page.locator(".match-message").first
    ).to_have_text("<b>Safe match message</b>")

    expect(
        page.locator(".match-message b")
    ).to_have_count(0)

    print("PASS: All six lifecycle statuses and terminal controls")


def test_responsive_layout(page):
    mock_auth(page)

    page.route(
        "**/matches/me?*",
        lambda route: fulfill(
            route,
            {
                "items": [
                    make_match(901, "pending")
                ],
                "total": 1,
                "limit": 20,
                "offset": 0,
                "has_more": False,
            },
        ),
    )

    for width in (1440, 768, 390):
        page.set_viewport_size(
            {"width": width, "height": 900}
        )

        page.goto(f"{BASE_URL}/web/matches")

        expect(
            page.locator(".match-card")
        ).to_have_count(1)

        overflow = page.evaluate(
            """
            () => document.documentElement.scrollWidth
                > window.innerWidth + 1
            """
        )

        assert not overflow, (
            f"Horizontal overflow at {width}px"
        )

    print("PASS: Responsive match dashboard")


def main():
    tests = (
        test_anonymous_redirect,
        test_profile_privacy,
        test_discovery_filters_and_pagination,
        test_invitation_submission,
        test_match_acceptance,
        test_match_lifecycle,
        test_responsive_layout,
    )

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True
        )

        try:
            for test in tests:
                context = browser.new_context(
                    viewport={
                        "width": 1440,
                        "height": 900,
                    },
                    service_workers="block",
                )

                try:
                    page = context.new_page()

                    prevent_unmocked_writes(page)

                    test(page)

                finally:
                    context.close()

        finally:
            browser.close()

    print(
        f"\nPASS: All {len(tests)} browser checks completed"
    )


if __name__ == "__main__":
    main()