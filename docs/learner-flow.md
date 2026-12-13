# Learner workflow

```mermaid
flowchart TD
  Start[Open PyLearn] --> Auth{Authenticated?}
  Auth -->|No| Login[Register or sign in]
  Login --> Dashboard[Student dashboard]
  Auth -->|Yes| Dashboard
  Dashboard --> Lesson[Choose chapter and lesson]
  Lesson --> Read[Read lesson pages and examples]
  Read --> Practice[Open exercise and Monaco editor]
  Practice --> Help[Optional hint / AI tutor]
  Help --> Practice
  Practice --> Submit[Submit or check Python code]
  Submit --> Exec[Backend validation and Judge0 execution]
  Exec --> Result{Result}
  Result -->|Needs revision| Practice
  Result -->|Accepted| Progress[Persist attempt and progress]
  Progress --> Quiz[Optional lesson quiz]
  Quiz --> Dashboard
  Dashboard --> Privacy[Account, export and privacy settings]
```

A separate staff route provides chapter, lesson, page and block management. Quiz and exercise operations require the permissions enforced by their backend views.
