"""Business services — factory for mock vs real database."""

from __future__ import annotations

from asset_manager.dal.database import is_db_available
from asset_manager.ui.mock_data import MockAssetService


def create_asset_service(prefer_db: bool = True):
    """Create the best available asset service.

    Args:
        prefer_db: If True (default), try database first; fallback to mock.

    Returns:
        MockAssetService or DatabaseAssetService — same interface.
    """
    if prefer_db and is_db_available():
        from asset_manager.core.services.db_asset_service import DatabaseAssetService
        return DatabaseAssetService()

    return MockAssetService()
