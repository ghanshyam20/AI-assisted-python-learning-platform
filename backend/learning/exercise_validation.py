"""Check whether generated exercise solutions pass their own tests."""

import ast
import re

from .grading_schema import InvalidGradingSchema, validate_test_cases

from .assessment_grader import (
    AssessmentConfigurationError,
    grade_lesson_code,
)
from .judge0_client import Judge0Error


class ExerciseValidationError(ValueError):
    """The generated exercise could not be verified."""


def validate_reference_solution(exercise):
    """Verify an AI-generated solution using the isolated grader."""

    solution = exercise.get("reference_solution")
    tests = exercise.get("test_cases")

    if not isinstance(solution, str) or not solution.strip():
        raise ExerciseValidationError("Missing reference solution.")

    # Fixed output cannot assess a value the student is allowed to choose.
    instructions = exercise.get("instructions", "")
    if not isinstance(instructions, str):
        raise ExerciseValidationError("Invalid exercise instructions.")

    personal_choice = re.search(
        r"\b(?:your\s+own|of\s+your\s+choice|"
        r"any\s+(?:name|city|word|number|value|string)|"
        r"choose\s+(?:your\s+own|any)|"
        r"pick\s+(?:your\s+own|any))\b",
        instructions,
        flags=re.IGNORECASE,
    )
    if (
        personal_choice
        and isinstance(tests, list)
        and any(isinstance(case, dict) and case.get("type", "output") == "output"
                for case in tests)
    ):
        raise ExerciseValidationError(
            "The instructions allow student-chosen values, but the test requires fixed output."
        )

    # Personal-value grading only checks literal assignments and direct prints.
    # A conversion or calculation question needs a different grading contract.
    if isinstance(tests, list) and len(tests) == 1 and isinstance(tests[0], dict):
        if tests[0].get("type") in ("variable_print_types", "variable_print_template"):
            instructions = exercise.get("instructions", "")
            operations = r"\b(convert|conversion|calculate|compute|multiply|divide|add|subtract|sum|average|plus|minus|increment|decrement)\b|[+*/%]"
            if re.search(operations, instructions, flags=re.IGNORECASE):
                raise ExerciseValidationError(
                    "This question asks for an operation that its variable tests cannot check."
                )

    try:
        mode = validate_test_cases(tests)
    except InvalidGradingSchema as error:
        raise ExerciseValidationError("Invalid grading test structure.") from error

    if mode == "output":
        # A fixed output alone cannot check a multi-step calculation. The
        # supported binary_operation rule covers only one direct operation.
        try:
            tree = ast.parse(solution)
        except SyntaxError as error:
            raise ExerciseValidationError("Reference solution has invalid syntax.") from error
        operations = [node for node in ast.walk(tree) if isinstance(node, ast.BinOp)]
        if len(operations) > 1:
            raise ExerciseValidationError(
                "Multi-step calculations require function tests with multiple inputs."
            )
        if operations and not any(
            concept.get("type") == "binary_operation"
            for case in tests for concept in case.get("required_concepts", [])
        ):
            raise ExerciseValidationError(
                "Arithmetic output test lacks an enforceable operation check."
            )

    if mode == "function":
        # A reference solution must implement every declared teaching objective.
        required_calls = set().union(*(set(case.get("required_calls", [])) for case in tests))
        if required_calls:
            try:
                tree = ast.parse(solution)
            except SyntaxError as error:
                raise ExerciseValidationError("Reference solution has invalid syntax.") from error
            calls = {
                node.func.id for node in ast.walk(tree)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            }
            if not required_calls.issubset(calls):
                raise ExerciseValidationError("Reference solution lacks required conversions or type checks.")

        # Reject discarded conversions: a required conversion whose result is
        # never used cannot be verified through function outputs.
        try:
            solution_tree = ast.parse(solution)
        except SyntaxError as error:
            raise ExerciseValidationError("Reference solution has invalid syntax.") from error
        for node in ast.walk(solution_tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for statement in node.body:
                if not isinstance(statement, ast.Assign) or len(statement.targets) != 1:
                    continue
                if not isinstance(statement.targets[0], ast.Name):
                    continue
                value = statement.value
                if not (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
                        and value.func.id in ("int", "float", "str")):
                    continue
                name = statement.targets[0].id
                uses = sum(isinstance(item, ast.Name) and item.id == name
                           and isinstance(item.ctx, ast.Load) for item in ast.walk(node))
                if not uses:
                    raise ExerciseValidationError(
                        "A converted value is discarded; make every required operation observable."
                    )

    try:
        passed = grade_lesson_code(solution, tests)
    except (AssessmentConfigurationError, Judge0Error) as error:
        raise ExerciseValidationError(
            "Reference solution verification failed."
        ) from error

    if not passed:
        raise ExerciseValidationError(
            "Reference solution does not pass its tests."
        )

    return True
