import requests
import json
import logging
import os
from datetime import datetime

# ── Config ────────────────────────────────────────────────────────────────────

TARGETS = [
    {"name": "Google",       "url": "https://www.google.com"},
    {"name": "GitHub",       "url": "https://github.com"},
    {"name": "Cloudflare",   "url": "https://www.cloudflare.com"},
    {"name": "Fake Service", "url": "https://thisdomaindoesnotexist.example"},  # intentional failure
]

TIMEOUT_SECONDS = 5
LOG_DIR         = "logs"
REPORT_DIR      = "reports"

# ── Logging ───────────────────────────────────────────────────────────────────

os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.FileHandler(f"{LOG_DIR}/checker.log"),
        logging.StreamHandler(),          # also print to terminal
    ],
)
log = logging.getLogger(__name__)

# ── Core logic ────────────────────────────────────────────────────────────────

def check_service(name: str, url: str) -> dict:
    """
    Check a single URL.
    Returns a result dict with status, response time, and any error.
    """
    result = {
        "name":          name,
        "url":           url,
        "timestamp":     datetime.utcnow().isoformat() + "Z",
        "status":        None,   # "UP" | "DOWN"
        "http_code":     None,
        "response_ms":   None,
        "error":         None,
    }

    try:
        response = requests.get(url, timeout=TIMEOUT_SECONDS)
        result["http_code"]   = response.status_code
        result["response_ms"] = round(response.elapsed.total_seconds() * 1000)
        result["status"]      = "UP" if response.ok else "DOWN"

    except requests.exceptions.ConnectionError as e:
        result["status"] = "DOWN"
        result["error"]  = f"Connection error: {e}"

    except requests.exceptions.Timeout:
        result["status"] = "DOWN"
        result["error"]  = f"Timed out after {TIMEOUT_SECONDS}s"

    except requests.exceptions.RequestException as e:
        result["status"] = "DOWN"
        result["error"]  = f"Request failed: {e}"

    return result


def run_checks(targets: list) -> list:
    """Run checks against all targets and return results."""
    results = []
    for target in targets:
        result = check_service(target["name"], target["url"])
        results.append(result)

        if result["status"] == "UP":
            log.info(f"[UP]   {result['name']} — {result['response_ms']}ms  (HTTP {result['http_code']})")
        else:
            http_info = result['error'] or f"HTTP {result['http_code']}"
            log.warning(f"[DOWN] {result['name']} — {http_info}")

    return results


def save_report(results: list) -> str:
    """Save results as a JSON report file. Returns the file path."""
    timestamp   = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    report_path = f"{REPORT_DIR}/report_{timestamp}.json"

    report = {
        "run_at":  datetime.utcnow().isoformat() + "Z",
        "total":   len(results),
        "up":      sum(1 for r in results if r["status"] == "UP"),
        "down":    sum(1 for r in results if r["status"] == "DOWN"),
        "results": results,
    }

    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    log.info(f"Report saved → {report_path}")
    return report_path


def print_summary(results: list):
    """Print a human-readable summary to the terminal."""
    up   = [r for r in results if r["status"] == "UP"]
    down = [r for r in results if r["status"] == "DOWN"]

    print("\n" + "=" * 50)
    print(f"  HEALTH CHECK SUMMARY")
    print("=" * 50)
    print(f"  ✅  UP:    {len(up)}")
    print(f"  ❌  DOWN:  {len(down)}")

    if down:
        print("\n  Services down:")
        for r in down:
            detail = r['error'] or f"HTTP {r['http_code']}"
            print(f"    - {r['name']}  ({detail})")

    print("=" * 50 + "\n")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    log.info("Starting health checks...")
    results = run_checks(TARGETS)
    save_report(results)
    print_summary(results)