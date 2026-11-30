import pytest
from app.cli.provision_staff import provision_staff_account
from app.models.staff_account import StaffAccount
from app.schemas.staff import StaffAccountPublic


def test_staff_account_default_role(db):
    account = StaffAccount(
        identifier="default-admin",
        display_name="Default Admin",
        access_key_hash="hash-1234",
    )
    db.add(account)
    db.commit()
    db.refresh(account)

    assert account.role == "admin"
    public_dto = StaffAccountPublic.model_validate(account)
    assert public_dto.role == "admin"


def test_provision_staff_role_handling(db):
    # Provision technician
    tech = provision_staff_account(
        db=db,
        identifier="field-tech-1",
        display_name="Field Technician 1",
        plain_key="technician-secret-key-123",
        role="technician",
    )
    assert tech.role == "technician"

    # Provision admin explicitly
    admin = provision_staff_account(
        db=db,
        identifier="campus-admin-1",
        display_name="Campus Admin 1",
        plain_key="admin-secret-key-12345",
        role="admin",
    )
    assert admin.role == "admin"

    # Provision with invalid role
    with pytest.raises(ValueError, match="Invalid role"):
        provision_staff_account(
            db=db,
            identifier="invalid-user",
            display_name="Invalid Role User",
            plain_key="invalid-secret-key-123",
            role="superhero",
        )
