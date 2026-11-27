"""Start the local API from the repository root: python project/main.py."""

import uvicorn

from carecontinuity.api import app

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False)
