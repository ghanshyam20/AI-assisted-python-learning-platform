"""Check whether generated exercise solutions pass their own tests."""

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

    # Personal-value grading only checks literal assignments and direct prints.
    # A conversion or calculation question needs a different grading contract.
    if isinstance(tests, list) and len(tests) == 1 and isinstance(tests[0], dict):
        if tests[0].get("type") == "variable_print_types":
            import re
            instructions = exercise.get("instructions", "")
            operations = r"\b(convert|conversion|calculate|compute|multiply|divide|add|subtract|sum|average|plus|minus|increment|decrement)\b|[+*/%]"
            if re.search(operations, instructions, flags=re.IGNORECASE):
                raise ExerciseValidationError(
                    "This question asks for an operation that its variable tests cannot check."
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
