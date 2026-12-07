"""Compare results returned by isolated Python assessments."""

import json
import math


def function_result_matches(result, expected, expected_type=None):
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

    # New runner sends a typed envelope; old runner outputs remain supported.
    if isinstance(actual, dict) and set(actual) == {"__pylearn_result_type__", "value"}:
        actual_type = actual["__pylearn_result_type__"]
        actual = actual["value"]
    else:
        actual_type = {"list": "list", "dict": "dict", "str": "str", "int": "int", "float": "float", "bool": "bool", "NoneType": "NoneType"}.get(type(actual).__name__)

    if expected_type is not None and actual_type != expected_type:
        return False

    # Python considers True == 1, but JSON booleans and numbers differ.
    if type(actual) is not type(expected):
        return False

    if type(actual) is float:
        return (
            math.isfinite(actual)
            and math.isfinite(expected)
            and math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12)
        )

    return actual == expected
