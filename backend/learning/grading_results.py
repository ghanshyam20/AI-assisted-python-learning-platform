"""Compare results returned by isolated Python assessments."""

import json


def function_result_matches(result, expected):
    """Check a successful Judge0 result against the expected JSON value."""

    if result.get("status_id") != 3:
        return False

    stdout = result.get("stdout")
    if not isinstance(stdout, str):
        return False

    try:
        actual = json.loads(stdout.strip())
    except (ValueError, TypeError):
        return False

    # Python considers True == 1, but JSON booleans and numbers differ.
    if type(actual) is not type(expected):
        return False

    return actual == expected
