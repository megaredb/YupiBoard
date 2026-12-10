"""Development server with auto-reload (``pnpm be dev``).

``fastapi dev`` reloads through uvicorn, which on Windows restarts the server by sending
CTRL_C_EVENT. Windows delivers that event to every process on the console, so the ``pnpm``/``cmd``
wrappers around the server received it too and the whole command died ("Terminate batch job").
watchfiles stops only the server process (TerminateProcess on Windows, SIGINT elsewhere).
"""

from pathlib import Path

import uvicorn
from watchfiles import PythonFilter, run_process

APP_DIR = Path(__file__).resolve().parents[1]
HOST = "0.0.0.0"
PORT = 8080


def serve() -> None:
    uvicorn.run("app.main:app", host=HOST, port=PORT)


def main() -> None:
    run_process(APP_DIR, target=serve, watch_filter=PythonFilter())


if __name__ == "__main__":
    main()
