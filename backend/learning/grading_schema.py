"""Validate the structure of generated Python assessment tests."""


class InvalidGradingSchema(ValueError):
    pass


def validate_test_cases(test_cases):
    """Return a validated grading mode without executing student code."""

    if not isinstance(test_cases, list) or not test_cases:
        raise InvalidGradingSchema("At least one test case is required.")

    if len(test_cases) > 10:
        raise InvalidGradingSchema("Too many test cases.")

    modes = set()

    for case in test_cases:
        if not isinstance(case, dict):
            raise InvalidGradingSchema("Each test case must be an object.")

        mode = case.get("type", "output")
        modes.add(mode)

        if mode == "output":
            if not isinstance(case.get("expected_output"), str):
                raise InvalidGradingSchema("Output test requires expected_output.")

            # Accept only concept checks that our grader can enforce.
            concepts = case.get("required_concepts", [])
            if not isinstance(concepts, list) or len(concepts) > 5:
                raise InvalidGradingSchema("required_concepts must be an array of at most five supported checks.")

            for concept in concepts:
                if not isinstance(concept, dict):
                    raise InvalidGradingSchema("Invalid concept definition.")
                kind = concept.get("type")
                name = concept.get("name")
                if not isinstance(name, str) or not name.isidentifier():
                    raise InvalidGradingSchema("Invalid variable name.")
                if kind in ("variable_assignment", "int_conversion", "float_conversion", "str_conversion", "print_variable"):
                    if set(concept) != {"type", "name"}:
                        raise InvalidGradingSchema("Unsupported concept fields.")
                elif kind == "variable_value":
                    if set(concept) != {"type", "name", "value"} or type(concept["value"]) not in (str, int, float, bool):
                        raise InvalidGradingSchema("Invalid required variable value.")
                elif kind == "binary_operation":
                    if set(concept) != {"type", "name", "operator", "operands"}:
                        raise InvalidGradingSchema("Invalid operation fields.")
                    if concept["operator"] not in ("add", "subtract", "multiply", "divide", "floor_divide", "modulo"):
                        raise InvalidGradingSchema("Unsupported operation.")
                    operands = concept["operands"]
                    if not isinstance(operands, list) or len(operands) != 2 or not all(isinstance(item, str) and item.isidentifier() for item in operands):
                        raise InvalidGradingSchema("Invalid operation operands.")
                else:
                    raise InvalidGradingSchema(f"Unsupported Python concept {kind!r}; use only variable_assignment, int_conversion, float_conversion, str_conversion, variable_value, binary_operation or print_variable.")

        elif mode == "variable_print_template":
            if len(test_cases) != 1:
                raise InvalidGradingSchema("Template tests require one case.")

            variables = case.get("variables")
            lines = case.get("lines")
            if not isinstance(variables, list) or not 1 <= len(variables) <= 5:
                raise InvalidGradingSchema("Invalid template variables.")
            if not isinstance(lines, list) or not 1 <= len(lines) <= 10:
                raise InvalidGradingSchema("Invalid template output lines.")

            names = set()
            for variable in variables:
                if not isinstance(variable, dict) or set(variable) != {"name", "type"}:
                    raise InvalidGradingSchema("Invalid template variable definition.")
                name = variable["name"]
                if not isinstance(name, str) or not name.isidentifier() or name in names:
                    raise InvalidGradingSchema("Invalid template variable name.")
                if variable["type"] not in ("str", "int", "float"):
                    raise InvalidGradingSchema("Unsupported template variable type.")
                names.add(name)

            referenced = set()
            for line in lines:
                if not isinstance(line, dict) or len(line) != 1:
                    raise InvalidGradingSchema("Invalid template output line.")
                if "text" in line:
                    if not isinstance(line["text"], str) or "\n" in line["text"] or "\r" in line["text"]:
                        raise InvalidGradingSchema("Invalid fixed output line.")
                elif "variable" in line:
                    if not isinstance(line["variable"], str) or line["variable"] not in names:
                        raise InvalidGradingSchema("Unknown template output variable.")
                    referenced.add(line["variable"])
                else:
                    raise InvalidGradingSchema("Unsupported template output line.")
            if referenced != names:
                raise InvalidGradingSchema("Every template variable must be printed.")

        elif mode == "variable_print_types":
            if len(test_cases) != 1:
                raise InvalidGradingSchema("Variable tests require one case.")

            variables = case.get("variables")
            if not isinstance(variables, list) or not 1 <= len(variables) <= 5:
                raise InvalidGradingSchema("Invalid variable requirements.")

            names = set()
            for variable in variables:
                if not isinstance(variable, dict) or set(variable) != {"name", "type"}:
                    raise InvalidGradingSchema("Invalid variable definition.")

                name = variable["name"]
                if not isinstance(name, str) or not name.isidentifier() or name in names:
                    raise InvalidGradingSchema("Invalid variable name.")

                if variable["type"] not in ("str", "int", "float"):
                    raise InvalidGradingSchema("Unsupported variable type.")

                names.add(name)

        elif mode == "function":
            expected_type = case.get("expected_type")
            if expected_type is not None and expected_type not in (
                "tuple", "list", "dict", "str", "int", "float", "bool", "NoneType"
            ):
                raise InvalidGradingSchema("Unsupported expected return type.")
            required_calls = case.get("required_calls", [])
            if (not isinstance(required_calls, list)
                or len(required_calls) > 5
                or any(name not in ("int", "float", "str", "type") for name in required_calls)
                or len(set(required_calls)) != len(required_calls)):
                raise InvalidGradingSchema("Invalid required function calls.")
            if (
                not isinstance(case.get("function_name"), str)
                or not case["function_name"].isidentifier()
                or not isinstance(case.get("args"), list)
                or not isinstance(case.get("expected"), (str, int, float, bool, list, dict, type(None)))
            ):
                raise InvalidGradingSchema("Invalid function test case.")

        else:
            raise InvalidGradingSchema("Unsupported test type.")

    if len(modes) != 1:
        raise InvalidGradingSchema("Mixed test types are not supported.")

    return modes.pop()
