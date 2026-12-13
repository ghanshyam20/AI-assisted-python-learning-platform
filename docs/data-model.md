# Data model — conceptual ER diagram

```mermaid
erDiagram
  USER ||--o{ EXERCISE_ATTEMPT : submits
  USER ||--o{ STUDENT_PROGRESS : tracks
  USER ||--o{ LESSON_EXERCISE_PROGRESS : completes
  USER ||--o{ LESSON_PRACTICE_STATE : resumes
  USER ||--o{ LESSON_QUIZ_ATTEMPT : takes
  USER ||--o{ LESSON_TUTOR_MESSAGE : sends
  USER ||--o{ AI_USAGE : consumes
  USER ||--o{ PRIVACY_REQUEST : creates
  CHAPTER ||--o{ LESSON : contains
  LESSON ||--o{ LESSON_PAGE : contains
  LESSON_PAGE ||--o{ PAGE_BLOCK : contains
  LESSON ||--o{ EXERCISE : provides
  EXERCISE ||--o{ EXERCISE_ATTEMPT : receives
```

Conceptual relationships only. Refer to `backend/accounts/models.py`, `backend/learning/models.py` and their migrations for exact field definitions, foreign-key optionality and constraints.
