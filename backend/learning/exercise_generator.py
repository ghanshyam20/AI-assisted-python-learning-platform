from .grading_schema import InvalidGradingSchema, validate_test_cases
import json
import os

from openai import OpenAI, OpenAIError


class ExerciseGenerationError(Exception):
    pass


def generate_exercise(topic, difficulty):
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ExerciseGenerationError("OpenAI API key is missing.")

    client = OpenAI(
        api_key=api_key,
        timeout=30.0,
        max_retries=0,
    )

    prompt = (
        f"Create one {difficulty} Python exercise about {topic}.\n"
        "Keep the question focused on the topic.\n"
        "The program must print a deterministic result.\n"
        "Do not use input(), files, packages or randomness.\n"
        "Return JSON with these fields:\n"
        "title: short exercise title\n"
        "instructions: clear question for the student\n"
        "starter_code: initial code for the editor\n"
        "reference_solution: working Python solution\n"
        "test_cases: array with one object containing expected_output\n"
        "hints: array of exactly three progressive hints\n"
        "Hint 1: small clue.\n"
        "Hint 2: detailed approach without full code.\n"
        "Hint 3: complete solution with explanation.\n"
        "Do not reveal the answer in the question."
    )

    try:
        response = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            messages=[
                {
                    "role": "system",
                    "content": "Create clear Python programming exercises.",
                },
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=1100,
        )

        content = response.choices[0].message.content

        if not content:
            raise ExerciseGenerationError("AI returned no content.")

        exercise = json.loads(content)

        for field in (
            "title",
            "instructions",
            "starter_code",
            "reference_solution",
        ):
            if not isinstance(exercise.get(field), str):
                raise ExerciseGenerationError(
                    f"Invalid field: {field}"
                )

        tests = exercise.get("test_cases")
        hints = exercise.get("hints")

        if (
            not isinstance(tests, list)
            or len(tests) != 1
            or not isinstance(tests[0], dict)
            or not isinstance(tests[0].get("expected_output"), str)
        ):
            raise ExerciseGenerationError("Invalid test cases.")

        if (
            not isinstance(hints, list)
            or len(hints) != 3
            or not all(isinstance(hint, str) for hint in hints)
        ):
            raise ExerciseGenerationError("Invalid hints.")

        return exercise

    except (OpenAIError, ValueError, KeyError, IndexError) as error:
        raise ExerciseGenerationError(
            "Exercise generation failed."
        ) from error


def generate_lesson_exercises(lesson, slot, feedback=''):
    """Generate three alternatives for one exercise in a published lesson."""
    from .models import LessonPage

    pages = (
        LessonPage.objects.filter(lesson=lesson, published=True)
        .prefetch_related("blocks")
        .order_by("position", "id")
    )

    # Use the material students actually see, rather than only the lesson title.
    lesson_parts = [
        f"Chapter: {lesson.chapter.title}",
        f"Lesson: {lesson.title}",
        lesson.introduction,
        lesson.explanation,
        lesson.example_code,
    ]

    for page in pages:
        lesson_parts.append(page.title)
        for block in page.blocks.all():
            lesson_parts.append(block.content)

    lesson_context = "\n".join(part for part in lesson_parts if part)[:12000]

    if not lesson_context.strip():
        raise ExerciseGenerationError("Lesson has no content for exercise generation.")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ExerciseGenerationError("OpenAI API key is missing.")

    # Each slot focuses on a different application of the lesson concepts.
    slot_goals = {
        1: "Recognize and use the basic concept.",
        2: "Apply the concept in a small program.",
        3: "Combine two ideas from the lesson.",
        4: "Solve a practical beginner problem.",
        5: "Correctly handle a slightly more involved task.",
        6: "Demonstrate independent understanding of the lesson.",
    }

    if slot not in slot_goals:
        raise ExerciseGenerationError("Invalid lesson exercise slot.")

    prompt = (
        f"Create exactly three distinct beginner Python exercises for slot {slot} of 6.\n"
        f"Learning goal: {slot_goals[slot]}\n"
        "The chapter and lesson titles define the subject of every exercise.\\n"
        "Every exercise must directly practice the named lesson topic.\\n"
        "Do not replace the lesson topic with general Python basics.\\n"
        "Use ONLY concepts covered in the lesson material below.\\n"
        "The three questions must test the same learning goal using different examples.\n"
        "Do not introduce unfamiliar Python syntax or concepts.\n"
        "Every question must have objectively verifiable requirements.\n"
        "For questions where students choose their own literal variable values, "
        "use type variable_print_types with variables in the required print order. "
        "Each variable needs a name and a type: str, int or float. "
        "Require exactly one print(variable) per variable.\n"
        "Use variable_print_types ONLY for simple literal assignments and direct print(variable) calls. "
        "Never ask for conversion, arithmetic, concatenation, or calculations in this mode.\n"
        "For conversion questions, specify fixed input values and exact expected output. "
        "Use output tests with required_concepts including an int_conversion, "
        "float_conversion, or str_conversion rule naming the variable that stores "
        "the conversion result. Print that variable.\n"
        "Otherwise specify exact values in the instructions and use output tests.\n"
        "Do not use input(), files, external packages or randomness.\n"
        "Return a JSON object with an exercises array containing exactly three objects.\n"
        "Each object must contain: title, instructions, starter_code, "
        "reference_solution, test_cases and hints.\n"
        "Each exercise must have test_cases as an array containing exactly one object.\n"
        "For output tests include expected_output and required_concepts.\n"
        "For personal-value questions use type variable_print_types and variables; "
        "do not include a fixed expected_output.\n"
        "The expected_output must exactly match what the reference_solution prints.\n"
        "If required_concepts includes variable_assignment, the reference_solution "
        "must assign that exact variable name and use it inside print().\n"
        "Never print a hardcoded value instead of the required variable.\n"
        "Check each reference_solution against its expected_output before responding.\n"
        "Example for student-chosen values: ask students to assign their "
        "own city to a string variable named city and print(city). "
        "Use test_cases: "
        '[{"type": "variable_print_types", '
        '"variables": [{"name": "city", "type": "str"}]}].\\n'
        "Example for fixed output: ask students to assign the exact string "
        "Helsinki to city and print(city). "
        "Use test_cases: "
        '[{"type": "output", "expected_output": "Helsinki\\\\n", '
        '"required_concepts": [{"type": "variable_assignment", '
        '"name": "city"}]}].\\n'
        "Never use fixed expected_output for student-chosen values.\\n"
        "Do not invent unsupported concept types.\n"
        "Keep starter_code empty or use a short comment only.\n"
        "Never put the reference solution inside starter_code.\n"
        "hints must contain exactly three progressive strings.\n"
        "The third hint should explain the full solution.\n"
        "Do not reveal the solution in the instructions.\n\n"
        f"LESSON MATERIAL:\n{lesson_context}"
    )


    if feedback:
        prompt += (
            "\nPrevious generated exercise failed validation. "
            "Regenerate three questions and correct this issue:\n"
            + feedback[:3000]
        )

    client = OpenAI(api_key=api_key, timeout=45.0, max_retries=0)

    try:
        response = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            messages=[
                {
                    "role": "system",
                    "content": "Write clear, lesson-specific Python exercises for beginners.",
                },
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=3500,
        )

        content = response.choices[0].message.content
        if not content:
            raise ExerciseGenerationError("AI returned no exercises.")

        result = json.loads(content)
        exercises = result.get("exercises")

        if not isinstance(exercises, list) or len(exercises) != 3:
            raise ExerciseGenerationError("Expected exactly three exercises.")

        for exercise in exercises:
            if not isinstance(exercise, dict):
                raise ExerciseGenerationError("Invalid exercise data.")

            for field in ("title", "instructions", "starter_code", "reference_solution"):
                if not isinstance(exercise.get(field), str) or not exercise[field].strip():
                    raise ExerciseGenerationError(f"Invalid exercise field: {field}")

            tests = exercise.get("test_cases")
            try:
                mode = validate_test_cases(tests)
            except InvalidGradingSchema as error:
                raise ExerciseGenerationError(
                    "Invalid exercise test cases."
                ) from error

            # Function tests are not supported by the submission API yet.
            if mode not in ("output", "variable_print_types") or len(tests) != 1:
                raise ExerciseGenerationError(
                    "Only one output test is currently supported."
                )

            # A conversion must have a matching rule, not just matching output.
            import re
            instructions = exercise["instructions"]
            if mode == "output" and re.search(r"\b(convert|conversion)\b", instructions, re.I):
                concepts = tests[0].get("required_concepts", [])
                if not any(item.get("type") in ("int_conversion", "float_conversion", "str_conversion") for item in concepts if isinstance(item, dict)):
                    raise ExerciseGenerationError("Conversion question has no conversion check.")

            # Require grading criteria in every new lesson exercise.
            if mode == "output" and "required_concepts" not in tests[0]:
                raise ExerciseGenerationError(
                    "Generated exercise is missing grading criteria."
                )

            hints = exercise.get("hints")
            if (
                not isinstance(hints, list)
                or len(hints) != 3
                or not all(isinstance(hint, str) and hint.strip() for hint in hints)
            ):
                raise ExerciseGenerationError("Invalid exercise hints.")

        return exercises

    except (OpenAIError, ValueError, KeyError, IndexError, TypeError) as error:
        raise ExerciseGenerationError("Lesson exercise generation failed.") from error
