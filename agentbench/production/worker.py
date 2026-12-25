"""Run with python -m agentbench.production.worker."""
import argparse
import logging
import time
from .store import PostgresStore
from .jobs import process_one

log = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="Process durable AgentBench jobs")
    parser.add_argument("--once", action="store_true", help="Process at most one cell")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    store = PostgresStore()
    while True:
        worked = process_one(store)
        if args.once:
            return
        if not worked:
            time.sleep(1)


if __name__ == "__main__":
    main()
