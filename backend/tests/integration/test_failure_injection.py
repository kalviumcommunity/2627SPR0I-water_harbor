import io
from unittest.mock import MagicMock, patch
from PIL import Image
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from app.core.storage import StorageBackend, StorageError, get_storage
from app.main import app
from app.models.report import IssueReport
from app.models.water_point import WaterPoint


def _make_valid_png() -> bytes:
    img = Image.new("RGB", (20, 20), color="blue")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_storage_disconnect_during_report_upload(client: TestClient, db: Session):
    """
    Scenario 1: Storage backend disconnects or throws StorageError when saving photo.
    API must return 503 Service Unavailable and no partial report row may exist in DB.
    """
    wp = WaterPoint(name="Failure Test Station 1", location="West Tower", is_active=True)
    db.add(wp)
    db.commit()
    db.refresh(wp)

    mock_storage = MagicMock(spec=StorageBackend)
    mock_storage.save.side_effect = StorageError("Connection to object storage timed out")

    app.dependency_overrides[get_storage] = lambda: mock_storage
    try:
        sample_png = _make_valid_png()
        files = {
            "photo": ("leak.png", io.BytesIO(sample_png), "image/png"),
        }
        data = {
            "water_point_id": str(wp.id),
            "description": "Fountain spraying water onto electrical outlet",
        }

        res = client.post(
            "/api/reports",
            data=data,
            files=files,
            headers={"Origin": "http://localhost:5173"},
        )

        assert res.status_code == 503
        assert "Unable to store uploaded photo" in res.json()["detail"]

        # Ensure no report was committed to database
        db.expire_all()
        created_reports = db.query(IssueReport).filter_by(water_point_id=wp.id).all()
        assert len(created_reports) == 0
    finally:
        app.dependency_overrides.pop(get_storage, None)


def test_database_failure_during_report_creation_compensates_photo(client: TestClient, db: Session):
    """
    Scenario 2: Database drops/fails during report creation after photo is saved to storage.
    API must rollback and compensate by deleting the saved photo from object storage.
    """
    wp = WaterPoint(name="Failure Test Station 2", location="East Tower", is_active=True)
    db.add(wp)
    db.commit()
    db.refresh(wp)

    mock_storage = MagicMock(spec=StorageBackend)
    saved_keys = []

    def mock_save(key, data, content_type):
        saved_keys.append(key)

    mock_storage.save.side_effect = mock_save

    app.dependency_overrides[get_storage] = lambda: mock_storage
    try:
        sample_png = _make_valid_png()
        files = {
            "photo": ("leak.png", io.BytesIO(sample_png), "image/png"),
        }
        data = {
            "water_point_id": str(wp.id),
            "description": "Fountain spraying water onto electrical outlet",
        }

        from app.services.report_service import report_service as report_service_instance

        with patch.object(report_service_instance, "create_issue_report") as mock_create:
            mock_create.side_effect = OperationalError("connection dropped by server", {}, None)

            with TestClient(app, raise_server_exceptions=False) as safe_client:
                res = safe_client.post(
                    "/api/reports",
                    data=data,
                    files=files,
                    headers={"Origin": "http://localhost:5173"},
                )
                assert res.status_code == 500

            # Verify compensation: storage.delete was called on the photo_key that was saved
            assert len(saved_keys) == 1
            mock_storage.delete.assert_called_once_with(saved_keys[0])
    finally:
        app.dependency_overrides.pop(get_storage, None)
