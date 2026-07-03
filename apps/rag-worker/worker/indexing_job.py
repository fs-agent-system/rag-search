import os
import time


def main() -> None:
    print("rag-worker ready", flush=True)
    while True:
        time.sleep(int(os.getenv("WORKER_POLL_SECONDS", "10")))


if __name__ == "__main__":
    main()
