"""Execute student code through an isolated Judge0 service."""

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request


class Judge0Error(Exception):
    """The execution service is unavailable or returned an invalid result."""


def execute_piston_python(code, stdin=""):
    """Execute Python through the locally hosted Piston API."""

    base_url = os.getenv("PISTON_URL", "").rstrip("/")
    parsed = urllib.parse.urlparse(base_url)

    if (
        parsed.scheme != "http"
        or parsed.hostname not in ("localhost", "127.0.0.1", "::1")
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise Judge0Error("Piston must use a local HTTP endpoint.")

    payload = {
        "language": "python",
        "version": "3.12.0",
        "files": [{"name": "main.py", "content": code}],
        "stdin": stdin,
        "run_timeout": 3000,
        "run_memory_limit": 134217728,
    }

    request = urllib.request.Request(
        f"{base_url}/api/v2/execute",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.load(response)
    except (
        urllib.error.URLError,
        TimeoutError,
        ValueError,
        OSError,
    ) as error:
        raise Judge0Error("Piston execution request failed.") from error

    run = result.get("run")
    if (
        not isinstance(run, dict)
        or not isinstance(run.get("stdout"), str)
        or not isinstance(run.get("stderr"), str)
        or run.get("status") not in (None, "RE", "TO", "SG")
    ):
        raise Judge0Error("Invalid Piston execution response.")

    succeeded = (
        run.get("code") == 0
        and run.get("signal") is None
        and run.get("status") is None
    )

    return {
        "status_id": 3 if succeeded else 11,
        "stdout": run["stdout"],
        "stderr": run["stderr"],
        "compile_output": "",
        "message": run.get("message") or "",
    }



def execute_rapidapi_python(code, stdin=""):
    """Execute Python 3.12 using Judge0 CE through RapidAPI."""
    import time
    import requests

    key = os.getenv("JUDGE0_RAPIDAPI_KEY", "").strip()
    if not key:
        raise Judge0Error("RapidAPI key is not configured.")

    base_url = "https://judge0-ce.p.rapidapi.com"
    headers = {
        "X-RapidAPI-Key": key,
        "X-RapidAPI-Host": "judge0-ce.p.rapidapi.com",
    }

    try:
        response = requests.post(
            f"{base_url}/submissions",
            params={"base64_encoded": "false", "wait": "false"},
            headers=headers,
            json={
                "language_id": 100,
                "source_code": code,
                "stdin": stdin,
                "cpu_time_limit": 2,
                "wall_time_limit": 5,
                "memory_limit": 128000,
                "enable_network": False,
            },
            timeout=15,
        )
        response.raise_for_status()
        submission = response.json()
        token = submission.get("token")
        if not isinstance(token, str) or not token:
            raise Judge0Error("Judge0 did not return a submission token.")

        for attempt in range(20):
            if attempt:
                time.sleep(0.75)

            response = requests.get(
                f"{base_url}/submissions/{urllib.parse.quote(token, safe='')}",
                params={"base64_encoded": "false"},
                headers=headers,
                timeout=15,
            )
            response.raise_for_status()
            result = response.json()

            status = result.get("status")
            status_id = status.get("id") if isinstance(status, dict) else None

            if status_id in (1, 2):
                continue

            if not isinstance(status_id, int):
                raise Judge0Error("Invalid Judge0 execution status.")

            return {
                "status_id": status_id,
                "stdout": result.get("stdout") or "",
                "stderr": result.get("stderr") or "",
                "compile_output": result.get("compile_output") or "",
                "message": result.get("message") or "",
            }

        raise Judge0Error("Judge0 execution timed out.")

    except (requests.RequestException, ValueError, TypeError) as error:
        raise Judge0Error("RapidAPI execution request failed.") from error


def execute_python(code, stdin=""):
    """Run Python using the configured execution service."""

    if os.getenv("PISTON_URL"):
        return execute_piston_python(code, stdin)

    if os.getenv("JUDGE0_RAPIDAPI_KEY", "").strip():
        return execute_rapidapi_python(code, stdin)


    base_url = os.getenv("JUDGE0_URL", "").rstrip("/")
    token = os.getenv("JUDGE0_AUTH_TOKEN", "")

    if not base_url:
        raise Judge0Error("Code execution service is not configured.")

    # Only use a local HTTP endpoint or HTTPS for a remote Judge0 service.
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise Judge0Error("Invalid execution service URL.")

    if parsed.scheme == "http" and parsed.hostname not in (
        "localhost",
        "127.0.0.1",
        "::1",
    ):
        raise Judge0Error("Remote execution services must use HTTPS.")

    if parsed.hostname not in ("localhost", "127.0.0.1", "::1") and not token:
        raise Judge0Error("Remote execution service authentication is missing.")

    def encode(value):
        return base64.b64encode(value.encode("utf-8")).decode("ascii")

    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Auth-Token"] = token

    payload = {
        "language_id": 71,
        "source_code": encode(code),
        "stdin": encode(stdin),
        "cpu_time_limit": 2,
        "wall_time_limit": 5,
        "memory_limit": 128000,
        "enable_network": False,
    }

    def send(method, path, body=None):
        request = urllib.request.Request(
            f"{base_url}{path}",
            data=json.dumps(body).encode("utf-8") if body is not None else None,
            headers=headers,
            method=method,
        )

        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.load(response)
        except (
            urllib.error.URLError,
            TimeoutError,
            ValueError,
            OSError,
        ) as error:
            raise Judge0Error("Code execution service request failed.") from error

    result = send(
        "POST",
        "/submissions?base64_encoded=true&wait=true",
        payload,
    )

    # Some Judge0 deployments do not support synchronous submissions.
    if "token" not in result and "status" not in result:
        raise Judge0Error("Invalid execution service response.")

    if "status" not in result:
        raise Judge0Error(
            "Execution service does not support synchronous submissions."
        )

    def decode(value):
        if not value:
            return ""
        try:
            return base64.b64decode(value, validate=True).decode(
                "utf-8", errors="replace"
            )
        except (ValueError, TypeError) as error:
            raise Judge0Error("Invalid encoded execution output.") from error

    return {
        "status_id": result["status"]["id"],
        "stdout": decode(result.get("stdout")),
        "stderr": decode(result.get("stderr")),
        "compile_output": decode(result.get("compile_output")),
        "message": decode(result.get("message")),
    }
