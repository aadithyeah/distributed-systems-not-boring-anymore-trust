import argparse
import os

from . import ops
from .http_server import serve
from .store import DEFAULT_DB_PATH, Store


def main():
    parser = argparse.ArgumentParser(
        description="PayFlow Distributed Systems Lab — Build it. "
                    "Break it. Understand it.")
    parser.add_argument(
        "--host", default=os.environ.get("PAYFLOW_HOST", "127.0.0.1"),
        help="Bind host (default: $PAYFLOW_HOST or 127.0.0.1; "
             "containers set 0.0.0.0)")
    try:
        env_port = int(os.environ.get("PAYFLOW_PORT", "8000"))
    except ValueError:
        parser.error("PAYFLOW_PORT must be an integer")
    parser.add_argument(
        "--port", type=int, default=env_port,
        help="Bind port (default: $PAYFLOW_PORT or 8000)")
    parser.add_argument("--db-path", default=None,
                        help="SQLite database file (default: $PAYFLOW_DB_PATH "
                             f"or {DEFAULT_DB_PATH})")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    ops.configure_logging()  # PAYFLOW_LOG_REQUESTS=1 -> JSON lines
    db_path = args.db_path or os.environ.get("PAYFLOW_DB_PATH") or DEFAULT_DB_PATH
    store = Store(db_path)
    server = serve(args.host, args.port, store)
    print(f"Database: {db_path}")
    if os.environ.get("PAYFLOW_EVENT_WORKER") == "1":
        # Optional background dispatcher; POST /api/v1/events/dispatch is
        # the deterministic path and works either way.
        store.start_background_dispatcher()
        print("Background event dispatcher: on")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
    finally:
        store.close()


if __name__ == "__main__":
    main()
