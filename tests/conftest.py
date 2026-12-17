import os

# Give the test suite a JWT secret so it can run without a real .env file.
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")

from pathlib import Path

import pytest


@pytest.fixture(scope="session", autouse=True)
def sample_files():
    """Create the small files the upload tests need, if they are missing."""
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    jpg = b"\xff\xd8\xff" + b"0" * 32
    files = {
        "test_image.png": png,
        "carbon (49).png": png,
        "test_image.jpg": jpg,
        "watsup.jpeg": jpg,
        "test_image.ico": b"\x00\x00\x01\x00",
    }
    for name, content in files.items():
        path = Path(name)
        if not path.exists():
            path.write_bytes(content)
    Path("uploads").mkdir(exist_ok=True)
