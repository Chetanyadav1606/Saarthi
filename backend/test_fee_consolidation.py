from unittest.mock import AsyncMock, patch
import pytest
from app.models.payment import FeeType
from app.models.user import User
from app.services.fees import fee_catalog
from app.services.payment_service import (
    TOTAL_ADMISSION_FEE,
    _admission_total_rupees,
    payment_service,
)


def test_fee_catalog_returns_rupees():
    """Fee catalogue must return amounts in rupees, not paise (Rule A-20, D-F33)."""
    # Admission
    assert fee_catalog.get_fee_amount("admission", fee_quota="merit") == 121_000
    assert fee_catalog.get_fee_amount("admission", fee_quota="management") == 150_000
    assert fee_catalog.get_fee_amount("admission") == 121_000

    # Hostel
    assert fee_catalog.get_fee_amount("hostel", hostel_room_type="single") == 37_500
    assert fee_catalog.get_fee_amount("hostel", hostel_room_type="double") == 27_500
    assert fee_catalog.get_fee_amount("hostel", hostel_room_type="triple") == 20_000
    assert fee_catalog.get_fee_amount("hostel") == 27_500

    # Mess
    assert fee_catalog.get_fee_amount("mess") == 15_000


def test_fee_catalog_matches_payment_service_totals():
    """Fee catalog merit admission fee must match payment_service.TOTAL_ADMISSION_FEE."""
    merit_fee = fee_catalog.get_fee_amount("admission", fee_quota="merit")
    assert merit_fee == TOTAL_ADMISSION_FEE == 121_000


def test_admission_total_rupees_derivation():
    """_admission_total_rupees returns rupees directly from fee_catalog."""
    user = User(
        email="student@saarthi.dev",
        full_name="Student",
        role="student",
        fee_quota="merit",
    )
    assert _admission_total_rupees(user) == 121_000

    mgmt_user = User(
        email="mgmt@saarthi.dev",
        full_name="Mgmt Student",
        role="student",
        fee_quota="management",
    )
    assert _admission_total_rupees(mgmt_user) == 150_000


@pytest.mark.asyncio
async def test_payment_service_expected_amount_rupees():
    """payment_service._expected_amount derives rupees without mixed unit scaling."""
    user = User(
        email="student2@saarthi.dev",
        full_name="Student 2",
        role="student",
        fee_quota="merit",
        hostel_room_type="double",
    )
    mock_session = AsyncMock()

    with patch.object(payment_service, "_captured_total", new_callable=AsyncMock) as mock_captured:
        mock_captured.return_value = 0

        # Full admission
        amount = await payment_service._expected_amount(
            mock_session, user, FeeType.ADMISSION_FULL.value
        )
        assert amount == 121_000

        # Hostel fee
        hostel_amount = await payment_service._expected_amount(
            mock_session, user, FeeType.HOSTEL_FEE.value
        )
        assert hostel_amount == 27_500
