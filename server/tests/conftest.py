import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="trainr-test-")
os.environ.update(DATABASE_URL=f"sqlite:///{_tmp}/test.db", DATA_DIR=f"{_tmp}/data", INTERNAL_TOKEN="test-token",
                  LIVEKIT_URL="wss://example.livekit.cloud", LIVEKIT_API_KEY="key",
                  LIVEKIT_API_SECRET="secret-for-tests-only-0123456789abcdef")
