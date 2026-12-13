# System architecture

```mermaid
flowchart LR
  Student[Student browser] --> React[React + TypeScript / Monaco]
  Staff[Staff browser] --> React
  React -->|Session + CSRF / REST| Django[Django REST API]
  Django -->|Models and migrations| PG[(PostgreSQL)]
  Django -->|Generated content, tutor, quizzes| OpenAI[OpenAI API]
  Django -->|Python submission| Judge[Judge0 CE / configured Piston]
  Django -->|Account messages| Email[Configured email backend]
  React -->|Optional browser Python runtime| Pyodide[Pyodide assets]
```

**Trust boundary:** grades, permissions and persistent progress are managed by Django, not the browser. The diagram shows integrations, not a guarantee that every external service is configured in every environment.
