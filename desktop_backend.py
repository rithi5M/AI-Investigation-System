import os
import sys

# The desktop shell must provide its private database URL.
database_url = os.environ.get("AI_INVESTIGATION_DATABASE_URL")

if not database_url:
    print("ERROR: Standalone database configuration is missing.")
    sys.exit(1)

# Configure the environment BEFORE importing the application.
os.environ["DATABASE_URL"] = database_url
os.environ["APP_ENV"] = "production"

import uvicorn
from app.main import app

if __name__ == "__main__":
    port = int(os.environ.get("AI_INVESTIGATION_PORT", "8765"))

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False,
    )
