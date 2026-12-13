import json
import os
import sys
import time
from urllib.request import urlopen


def main():
    url = "http://127.0.0.1:8000/health"
    expected = {"status": "ok", "model_version": sys.argv[1]}

    for _ in range(15):
        try:
            with urlopen(url, timeout=1) as response:
                status = response.status
                payload = json.load(response)
        except OSError as error:
            print(f"Waiting for /health: {error}", flush=True)
            time.sleep(1)
            continue

        if status != 200 or payload != expected:
            raise SystemExit(f"Unexpected /health response: HTTP {status}, {payload}")

        print(f"Smoke test passed: HTTP {status}, {payload}")
        return

    raise SystemExit("The API did not become ready")


if __name__ == "__main__":
    main()
