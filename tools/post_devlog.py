"""Send queued local progress updates to the one-file PythonAnywhere dev log.

Set DEVLOG_URL and DEVLOG_TOKEN. The queue stays on disk until posting succeeds.
"""
import hashlib
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "logs/devlog_queue.jsonl"
SENT = ROOT / "logs/devlog_sent.json"


def main():
    base = os.environ.get("DEVLOG_URL", "").rstrip("/")
    token = os.environ.get("DEVLOG_TOKEN", "")
    if not base or not token:
        raise SystemExit("Set DEVLOG_URL and DEVLOG_TOKEN before posting")
    completed = set(json.loads(SENT.read_text()) if SENT.exists() else [])
    if not QUEUE.exists():
        return
    for line in QUEUE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        key = hashlib.sha256(line.encode("utf-8")).hexdigest()
        if key in completed:
            continue
        payload = json.loads(line)
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            base + "/api/updates", data=data, method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + token,
                     "Idempotency-Key": key},
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.status not in (200, 201):
                raise RuntimeError(f"Unexpected status: {response.status}")
        completed.add(key)
        SENT.write_text(json.dumps(sorted(completed)), encoding="utf-8")
        print("Posted:", payload["title"])


if __name__ == "__main__":
    main()
