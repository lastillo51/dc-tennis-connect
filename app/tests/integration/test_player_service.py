"""PostgreSQL integration tests for player profile services."""

import os
from uuid import uuid4

import pytest

from app.api.schemas.player_profile import (
    PlayerProfileUpdate,
    PlayingPreference,
    SkillLevel,
)
from app.api.services.player_service import (
    PlayerNotFound,
    discover_players,
    get_discoverable_profile,
    get_my_profile,
    upsert_profile,
)
from app.db.models import Player, PlayerProfile


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)


def create_player(
    db,
    name,
    *,
    active=True,
):
    player = Player(
        email=f"player-service-{uuid4().hex}@example.test",
        password_hash="fictional-test-hash",
        display_name=name,
        is_active=active,
    )

    db.add(player)
    db.flush()

    return player


def profile_data(**overrides):
    values = {
        "skill_level": "intermediate",
        "playing_preference": "singles",
        "discoverable": True,
    }

    values.update(overrides)

    return PlayerProfileUpdate(**values)


@pytest.fixture
def directory(db_session):
    """Create a controlled fictional player directory."""

    viewer = create_player(
        db_session,
        "Viewer",
    )

    alex = create_player(
        db_session,
        "Alex",
    )

    jordan = create_player(
        db_session,
        "Jordan",
    )

    taylor = create_player(
        db_session,
        "Taylor",
    )

    private = create_player(
        db_session,
        "Private Player",
    )

    inactive = create_player(
        db_session,
        "Inactive Player",
        active=False,
    )

    no_profile = create_player(
        db_session,
        "No Profile",
    )

    for player, skill, preference, visible in [
        (viewer, "intermediate", "singles", True),
        (alex, "intermediate", "singles", True),
        (jordan, "beginner", "practice", True),
        (taylor, "advanced", "doubles", True),
        (private, "intermediate", "singles", False),
        (inactive, "intermediate", "singles", True),
    ]:
        db_session.add(
            PlayerProfile(
                player_id=player.id,
                skill_level=skill,
                playing_preference=preference,
                discoverable=visible,
            )
        )

    db_session.flush()

    return {
        "viewer": viewer,
        "alex": alex,
        "jordan": jordan,
        "taylor": taylor,
        "private": private,
        "inactive": inactive,
        "no_profile": no_profile,
    }


def test_create_profile(db_session):
    player = create_player(
        db_session,
        "New Player",
    )

    result = upsert_profile(
        db_session,
        player_id=player.id,
        data=profile_data(
            discoverable=False,
        ),
    )

    assert result.player_id == player.id
    assert result.discoverable is False

    stored = db_session.get(
        PlayerProfile,
        player.id,
    )

    assert stored is not None


def test_update_existing_profile(
    db_session,
    directory,
):
    player = directory["alex"]

    result = upsert_profile(
        db_session,
        player_id=player.id,
        data=profile_data(
            skill_level="advanced",
            playing_preference="doubles",
            bio="Updated biography",
        ),
    )

    assert result.skill_level == SkillLevel.ADVANCED

    assert (
        result.playing_preference
        == PlayingPreference.DOUBLES
    )

    assert result.bio == "Updated biography"


def test_private_owner_can_read_profile(
    db_session,
    directory,
):
    result = get_my_profile(
        db_session,
        player_id=directory["private"].id,
    )

    assert result.discoverable is False


def test_missing_own_profile(
    db_session,
    directory,
):
    with pytest.raises(PlayerNotFound):
        get_my_profile(
            db_session,
            player_id=directory["no_profile"].id,
        )


def test_inactive_player_cannot_update(
    db_session,
    directory,
):
    with pytest.raises(PlayerNotFound):
        upsert_profile(
            db_session,
            player_id=directory["inactive"].id,
            data=profile_data(),
        )


def test_discovery_excludes_hidden_players(
    db_session,
    directory,
):
    result = discover_players(
        db_session,
        viewer_id=directory["viewer"].id,
        limit=50,
    )

    ids = {
        item.player_id
        for item in result.items
    }

    assert directory["alex"].id in ids
    assert directory["jordan"].id in ids
    assert directory["taylor"].id in ids

    for name in (
        "viewer",
        "private",
        "inactive",
        "no_profile",
    ):
        assert directory[name].id not in ids


def test_discovery_skill_filter(
    db_session,
    directory,
):
    result = discover_players(
        db_session,
        viewer_id=directory["viewer"].id,
        skill_level=SkillLevel.INTERMEDIATE,
    )

    assert result.items

    assert all(
        item.skill_level == SkillLevel.INTERMEDIATE
        for item in result.items
    )

    assert directory["alex"].id in {
        item.player_id
        for item in result.items
    }


def test_discovery_preference_filter(
    db_session,
    directory,
):
    result = discover_players(
        db_session,
        viewer_id=directory["viewer"].id,
        playing_preference=PlayingPreference.PRACTICE,
    )

    assert result.items

    assert all(
        item.playing_preference
        == PlayingPreference.PRACTICE
        for item in result.items
    )


def test_combined_discovery_filters(
    db_session,
    directory,
):
    result = discover_players(
        db_session,
        viewer_id=directory["viewer"].id,
        skill_level=SkillLevel.ADVANCED,
        playing_preference=PlayingPreference.DOUBLES,
    )

    assert directory["taylor"].id in {
        item.player_id
        for item in result.items
    }

    assert all(
        item.skill_level == SkillLevel.ADVANCED
        and item.playing_preference
        == PlayingPreference.DOUBLES
        for item in result.items
    )


def test_discovery_pagination(
    db_session,
    directory,
):
    viewer_id = directory["viewer"].id

    first = discover_players(
        db_session,
        viewer_id=viewer_id,
        limit=2,
        offset=0,
    )

    second = discover_players(
        db_session,
        viewer_id=viewer_id,
        limit=2,
        offset=2,
    )

    assert len(first.items) == 2
    assert first.has_more is True

    assert first.total == second.total

    first_ids = {
        item.player_id
        for item in first.items
    }

    second_ids = {
        item.player_id
        for item in second.items
    }

    assert not first_ids.intersection(second_ids)


def test_offset_beyond_results(
    db_session,
    directory,
):
    initial = discover_players(
        db_session,
        viewer_id=directory["viewer"].id,
    )

    result = discover_players(
        db_session,
        viewer_id=directory["viewer"].id,
        offset=initial.total,
    )

    assert result.items == []
    assert result.has_more is False


def test_discovery_has_deterministic_order(
    db_session,
    directory,
):
    result = discover_players(
        db_session,
        viewer_id=directory["viewer"].id,
        limit=50,
    )

    keys = [
        (item.display_name.lower(), item.player_id)
        for item in result.items
    ]

    assert keys == sorted(keys)


def test_read_discoverable_profile(
    db_session,
    directory,
):
    result = get_discoverable_profile(
        db_session,
        viewer_id=directory["viewer"].id,
        player_id=directory["alex"].id,
    )

    assert result.display_name == "Alex"

    assert set(result.model_dump()) == {
        "player_id",
        "display_name",
        "skill_level",
        "playing_preference",
        "availability_description",
        "bio",
    }


@pytest.mark.parametrize(
    "target",
    ["private", "inactive", "no_profile", "viewer"],
)
def test_unavailable_public_profile_rejected(
    db_session,
    directory,
    target,
):
    with pytest.raises(
        PlayerNotFound,
        match="Profile not found",
    ):
        get_discoverable_profile(
            db_session,
            viewer_id=directory["viewer"].id,
            player_id=directory[target].id,
        )


def test_private_profile_can_become_discoverable(
    db_session,
    directory,
):
    player = directory["private"]

    upsert_profile(
        db_session,
        player_id=player.id,
        data=profile_data(
            discoverable=True,
        ),
    )

    result = get_discoverable_profile(
        db_session,
        viewer_id=directory["viewer"].id,
        player_id=player.id,
    )

    assert result.player_id == player.id


def test_discoverability_can_be_revoked(
    db_session,
    directory,
):
    player = directory["alex"]

    upsert_profile(
        db_session,
        player_id=player.id,
        data=profile_data(
            discoverable=False,
        ),
    )

    with pytest.raises(PlayerNotFound):
        get_discoverable_profile(
            db_session,
            viewer_id=directory["viewer"].id,
            player_id=player.id,
        )

    result = discover_players(
        db_session,
        viewer_id=directory["viewer"].id,
        limit=50,
    )

    assert player.id not in {
        item.player_id
        for item in result.items
    }


@pytest.mark.parametrize(
    "limit,offset",
    [
        (0, 0),
        (51, 0),
        (20, -1),
        (20, 10001),
    ],
)
def test_service_pagination_bounds(
    db_session,
    directory,
    limit,
    offset,
):
    with pytest.raises(ValueError):
        discover_players(
            db_session,
            viewer_id=directory["viewer"].id,
            limit=limit,
            offset=offset,
        )


def test_inactive_viewer_cannot_discover(
    db_session,
    directory,
):
    with pytest.raises(PlayerNotFound):
        discover_players(
            db_session,
            viewer_id=directory["inactive"].id,
        )


def test_profile_update_requires_transaction(
    test_engine,
):
    from sqlalchemy.orm import Session

    with Session(test_engine) as db:
        with pytest.raises(
            RuntimeError,
            match="active transaction",
        ):
            upsert_profile(
                db,
                player_id=1,
                data=profile_data(),
            )