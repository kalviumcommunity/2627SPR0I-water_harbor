import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session
from app.models.campus_location import CampusLocation, CampusLocationType
from app.services.campus_location_service import campus_location_service


def test_campus_locations_single_query_loading_and_filtering(client: TestClient, db: Session):
    # Setup test tree hierarchy
    campus = CampusLocation(
        name="Main Campus North",
        location_type=CampusLocationType.CAMPUS.value,
        is_active=True,
        display_order=1,
    )
    db.add(campus)
    db.commit()
    db.refresh(campus)

    # Active building & floor
    bldg_active = CampusLocation(
        parent_id=campus.id,
        name="Engineering Building",
        location_type=CampusLocationType.BUILDING.value,
        is_active=True,
        display_order=1,
    )
    db.add(bldg_active)
    db.commit()
    db.refresh(bldg_active)

    floor_active = CampusLocation(
        parent_id=bldg_active.id,
        name="First Floor",
        location_type=CampusLocationType.FLOOR.value,
        is_active=True,
        display_order=1,
    )

    # Inactive building with an active child floor (should be pruned in memory!)
    bldg_inactive = CampusLocation(
        parent_id=campus.id,
        name="Old Science Building",
        location_type=CampusLocationType.BUILDING.value,
        is_active=False,
        display_order=2,
    )
    db.add_all([floor_active, bldg_inactive])
    db.commit()
    db.refresh(floor_active)
    db.refresh(bldg_inactive)

    floor_under_inactive = CampusLocation(
        parent_id=bldg_inactive.id,
        name="Basement Lab",
        location_type=CampusLocationType.FLOOR.value,
        is_active=True,
        display_order=1,
    )
    db.add(floor_under_inactive)
    db.commit()
    db.refresh(floor_under_inactive)

    # 1. Assert list_locations(include_inactive=False) performs EXACTLY ONE SQL query
    queries = []
    def capture_queries(conn, cursor, statement, parameters, context, executemany):
        queries.append(statement)

    bind = db.get_bind()
    event.listen(bind, "before_cursor_execute", capture_queries)
    try:
        active_locs = campus_location_service.list_locations(db, include_inactive=False)
    finally:
        event.remove(bind, "before_cursor_execute", capture_queries)

    assert len(queries) == 1, f"Expected 1 SQL query, executed {len(queries)}: {queries}"
    active_ids = {loc.id for loc in active_locs}
    assert campus.id in active_ids
    assert bldg_active.id in active_ids
    assert floor_active.id in active_ids
    assert bldg_inactive.id not in active_ids
    assert floor_under_inactive.id not in active_ids

    # 2. Assert list_locations(include_inactive=True) performs EXACTLY ONE SQL query
    queries.clear()
    event.listen(bind, "before_cursor_execute", capture_queries)
    try:
        all_locs = campus_location_service.list_locations(db, include_inactive=True)
    finally:
        event.remove(bind, "before_cursor_execute", capture_queries)

    assert len(queries) == 1, f"Expected 1 SQL query, executed {len(queries)}: {queries}"
    all_ids = {loc.id for loc in all_locs}
    assert bldg_inactive.id in all_ids
    assert floor_under_inactive.id in all_ids

    # 3. Verify public API endpoint works cleanly
    res = client.get("/api/campus-locations")
    assert res.status_code == 200
    res_ids = {loc["id"] for loc in res.json()}
    assert campus.id in res_ids
    assert bldg_inactive.id not in res_ids
    assert floor_under_inactive.id not in res_ids
