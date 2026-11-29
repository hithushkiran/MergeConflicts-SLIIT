"""Start the local API from the repository root: python project/main.py."""

import uvicorn
import os

from carecontinuity.api import app

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("CARECONTINUITY_API_PORT", "8000")), workers=1, access_log=False)
