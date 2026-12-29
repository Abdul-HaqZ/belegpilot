import os
import sys
from pathlib import Path

# Isolated test database, no sample seeding.
os.environ["DATABASE_URL"] = "sqlite:///./test_belegpilot.db"
os.environ["BELEGPILOT_SEED_SAMPLES"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
