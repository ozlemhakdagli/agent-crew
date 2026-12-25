"""python -m agent_crew: start the page on this computer."""

import sys

import uvicorn

from .messages import AppError
from .web import create_app

PORT = 8030


def main() -> None:
    try:
        app = create_app()
    except AppError as error:
        sys.exit(error.message.en)
    print(f"Open http://localhost:{PORT}")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
