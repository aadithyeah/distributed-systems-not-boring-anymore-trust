import argparse
import os

from .http_server import serve
from .store import DEFAULT_DB_PATH, Store


def main():
    parser = argparse.ArgumentParser(
        description="PayFlow Distributed Systems Lab (Release 2+3: reliability + event-driven)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db-path", default=None,
                        help="SQLite database file (default: $PAYFLOW_DB_PATH "
                             f"or {DEFAULT_DB_PATH})")
    args = parser.parse_args()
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
