from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db.session import reconfigure_engine


@pytest.fixture()
def client(tmp_path: Path):
    db_path = tmp_path / "test.db"
    reconfigure_engine(f"sqlite:///{db_path}")
    from app.db import session as session_module
    from app.main import create_app

    session_module.Base.metadata.drop_all(bind=session_module.engine)
    session_module.Base.metadata.create_all(bind=session_module.engine)
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
