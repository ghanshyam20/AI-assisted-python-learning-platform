"""Prepare isolated function tests for Python exercises."""

import json


def build_function_test_code(student_code, function_name, args):
    """Build a Judge0 program that calls one student-defined function."""

    if not isinstance(function_name, str) or not function_name.isidentifier():
        raise ValueError("Invalid function name.")

    if not isinstance(args, list):
        raise ValueError("Function arguments must be a list.")

    # JSON serialization prevents arguments from becoming executable source.
    encoded_args = json.dumps(args)

    return (
        "import json\n"
        "import contextlib\n"
        "import io\n"
        "import sys\n"
        "namespace = {}\n"
        f"source = {student_code!r}\n"
        "with contextlib.redirect_stdout(io.StringIO()):\n"
        "    exec(compile(source, '<student>', 'exec'), namespace)\n"
        f"arguments = json.loads({encoded_args!r})\n"
        f"result = namespace[{function_name!r}](*arguments)\n"
        "print(json.dumps({'__pylearn_result_type__': type(result).__name__, 'value': result}))\n"
    )
