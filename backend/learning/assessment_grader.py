"""Grade lesson exercises using the isolated code execution service."""

import ast

from .function_grading import build_function_test_code
from .grading_results import function_result_matches
from .grading_schema import InvalidGradingSchema, validate_test_cases
from .judge0_client import execute_python


class AssessmentConfigurationError(ValueError):
    """The stored exercise cannot be assessed safely."""



def check_required_concepts(code, concepts):
    """Check that submitted code uses the concepts required by the exercise."""

    try:
        tree = ast.parse(code)
    except (SyntaxError, TypeError, ValueError):
        return False

    for concept in concepts:
        if not isinstance(concept, dict):
            return False

        if concept.get("type") == "variable_assignment":
            name = concept.get("name")

            if not isinstance(name, str) or not name.isidentifier():
                return False

            # Find a direct assignment to the variable requested in the exercise.
            assignments = [
                node for node in ast.walk(tree)
                if isinstance(node, ast.Assign)
                and any(
                    isinstance(target, ast.Name) and target.id == name
                    for target in node.targets
                )
            ]

            if not assignments:
                return False

        elif concept.get("type") in ("int_conversion", "float_conversion", "str_conversion"):
            function = concept["type"].split("_")[0]
            name = concept.get("name")
            # The converted result must be stored in the requested variable.
            converted = any(
                isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)
                and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name)
                and node.value.func.id == function
                and len(node.value.args) == 1
                and not node.value.keywords
                for node in ast.walk(tree)
            )
            if not converted:
                return False
            printed = any(
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "print"
                and any(isinstance(child, ast.Name) and child.id == name
                        for arg in node.args for child in ast.walk(arg))
                for node in ast.walk(tree)
            )
            if not printed:
                return False

        elif concept.get("type") == "variable_value":
            name = concept["name"]
            expected = concept["value"]
            assignments = [node for node in tree.body if isinstance(node, ast.Assign)
                           and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                           and node.targets[0].id == name]
            if len(assignments) != 1:
                return False
            try:
                actual = ast.literal_eval(assignments[0].value)
            except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
                return False
            if type(actual) is not type(expected) or actual != expected:
                return False

        elif concept.get("type") == "binary_operation":
            name = concept["name"]
            operands = concept["operands"]
            op_types = {"add": ast.Add, "subtract": ast.Sub, "multiply": ast.Mult,
                        "divide": ast.Div, "floor_divide": ast.FloorDiv, "modulo": ast.Mod}
            assignments = [node for node in tree.body if isinstance(node, ast.Assign)
                           and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                           and node.targets[0].id == name]
            if len(assignments) != 1:
                return False
            expression = assignments[0].value
            if not isinstance(expression, ast.BinOp) or not isinstance(expression.op, op_types[concept["operator"]]):
                return False
            if not isinstance(expression.left, ast.Name) or not isinstance(expression.right, ast.Name):
                return False
            actual = [expression.left.id, expression.right.id]
            if concept["operator"] in ("add", "multiply"):
                if sorted(actual) != sorted(operands):
                    return False
            elif actual != operands:
                return False

        elif concept.get("type") == "print_variable":
            name = concept["name"]
            if not any(
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "print"
                and len(node.args) == 1
                and not node.keywords
                and isinstance(node.args[0], ast.Name)
                and node.args[0].id == name
                for node in ast.walk(tree)
            ):
                return False

        else:
            return False

    return True


def grade_lesson_code(code, test_cases):
    """Return whether all configured tests pass."""

    try:
        mode = validate_test_cases(test_cases)
    except InvalidGradingSchema as error:
        raise AssessmentConfigurationError(
            "Invalid exercise tests."
        ) from error

    if mode == "output":
        concepts = test_cases[0].get("required_concepts", [])

        if not check_required_concepts(code, concepts):
            return False

        # Multiple output cases require input fixtures, which are not
        # implemented yet. Never silently grade only the first case.
        if len(test_cases) != 1:
            raise AssessmentConfigurationError(
                "Multiple output tests are not supported yet."
            )

        result = execute_python(code)

        return (
            result.get("status_id") == 3
            and isinstance(result.get("stdout"), str)
            and result["stdout"].strip()
            == test_cases[0]["expected_output"].strip()
        )

    if mode == "variable_print_template":
        try:
            tree = ast.parse(code)
        except (SyntaxError, ValueError, TypeError):
            return False

        case = test_cases[0]
        required = {item["name"]: item["type"] for item in case["variables"]}
        values = {}
        printed = []

        for statement in tree.body:
            if isinstance(statement, ast.Assign):
                if len(statement.targets) != 1 or not isinstance(statement.targets[0], ast.Name):
                    return False
                name = statement.targets[0].id
                if name not in required or name in values:
                    return False
                try:
                    value = ast.literal_eval(statement.value)
                except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
                    return False
                if type(value) is not {"str": str, "int": int, "float": float}[required[name]]:
                    return False
                values[name] = value
            elif isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
                call = statement.value
                if (not isinstance(call.func, ast.Name) or call.func.id != "print"
                        or len(call.args) != 1 or call.keywords):
                    return False
                argument = call.args[0]
                if isinstance(argument, ast.Name) and argument.id in required:
                    printed.append({"variable": argument.id})
                elif isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                    printed.append({"text": argument.value})
                else:
                    return False
            else:
                return False

        if set(values) != set(required) or printed != case["lines"]:
            return False

        expected_output = "\n".join(
            line["text"] if "text" in line else str(values[line["variable"]])
            for line in case["lines"]
        ) + "\n"
        result = execute_python(code)
        return (
            result.get("status_id") == 3
            and isinstance(result.get("stdout"), str)
            and result["stdout"] == expected_output
        )

    if mode == "variable_print_types":
        # Check the student's own values instead of expecting example values.
        try:
            tree = ast.parse(code)
        except (SyntaxError, ValueError, TypeError):
            return False

        required = test_cases[0]["variables"]
        names = [item["name"] for item in required]
        values = {}
        printed = []

        for statement in tree.body:
            if isinstance(statement, ast.Assign):
                if len(statement.targets) != 1:
                    return False

                target = statement.targets[0]
                if not isinstance(target, ast.Name):
                    return False

                if target.id not in names or target.id in values:
                    return False

                try:
                    value = ast.literal_eval(statement.value)
                except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
                    return False

                values[target.id] = value

            elif isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
                call = statement.value

                if not isinstance(call.func, ast.Name) or call.func.id != "print":
                    return False

                if len(call.args) != 1 or call.keywords:
                    return False

                if not isinstance(call.args[0], ast.Name):
                    return False

                printed.append(call.args[0].id)

            else:
                return False

        if printed != names or set(values) != set(names):
            return False

        python_types = {"str": str, "int": int, "float": float}

        for item in required:
            if type(values[item["name"]]) is not python_types[item["type"]]:
                return False

        expected_output = "\n".join(str(values[name]) for name in names)

        result = execute_python(code)

        return (
            result.get("status_id") == 3
            and isinstance(result.get("stdout"), str)
            and result["stdout"].strip() == expected_output
        )

    if mode == "function":
        # Enforce explicit teaching objectives independently of returned values.
        required_calls = set().union(*(set(case.get("required_calls", [])) for case in test_cases))
        if required_calls:
            try:
                tree = ast.parse(code)
            except SyntaxError:
                return False
            calls = {
                node.func.id for node in ast.walk(tree)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            }
            if not required_calls.issubset(calls):
                return False
        for case in test_cases:
            test_program = build_function_test_code(
                code,
                case["function_name"],
                case["args"],
            )

            result = execute_python(test_program)

            if not function_result_matches(
                result, case["expected"], case.get("expected_type")
            ):
                return False

        return True

    raise AssessmentConfigurationError(
        "Unsupported assessment format."
    )
