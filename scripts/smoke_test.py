import sys

import httpx


def main() -> int:
    checks = (
        ("/health", 200),
        ("/api/assets", 401),
        ("/.git/HEAD", None),
    )
    success = True
    with httpx.Client(base_url="http://127.0.0.1:7777", timeout=5.0, trust_env=False) as client:
        for path, expected_status in checks:
            try:
                response = client.get(path)
            except httpx.RequestError as exc:
                print(f"FAIL {path}: {exc}", file=sys.stderr)
                success = False
                continue

            if expected_status is None:
                passed = 400 <= response.status_code < 500
                expected = "4xx (not 200)"
            else:
                passed = response.status_code == expected_status
                expected = str(expected_status)
            result = "PASS" if passed else "FAIL"
            print(f"{result} {path}: {response.status_code} (expected {expected})")
            success = success and passed

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
