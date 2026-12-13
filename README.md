# PyLearn — AI-Assisted Python Learning Platform

PyLearn is a browser-based Python learning application developed for Metropolia's Multidisciplinary Innovation Project. Students work through structured chapters and lessons, practice in an embedded code editor, request AI assistance, complete quizzes, and review their progress. Staff maintain the learning content through a separate management interface.

This repository contains the actual application, not a standalone demo: a React/TypeScript frontend, Django REST API, PostgreSQL persistence, and integrations for AI-generated learning material and isolated Python execution.

## Contents

- [Architecture](#architecture)
- [Technology and external services](#technology-and-external-services)
- [Repository layout](#repository-layout)
- [Getting started on Linux](#getting-started-on-linux)
- [Getting started on Windows](#getting-started-on-windows)
- [Environment configuration](#environment-configuration)
- [API reference](#api-reference)
- [AI and execution design](#ai-and-execution-design)
- [Data model and workflows](#data-model-and-workflows)
- [Testing and quality checks](#testing-and-quality-checks)
- [Production deployment](#production-deployment)
- [Engineering problems and resolutions](#engineering-problems-and-resolutions)
- [Operational limitations](#operational-limitations)

## Architecture

The React application calls Django's `/api/auth/` and `/api/learning/` routes. Django enforces authentication, staff permissions, validates submissions and persists records in PostgreSQL. The backend calls OpenAI for generated educational content and a configured execution provider for running student code; the browser is not trusted to award grades or progress.

### Database ER Diagram

![PyLearn Database ER Diagram](docs/images/er_diagram_py_learn.jpg)

### Platform User Flow

![PyLearn Platform User Flow](docs/images/Platform%20user%20flow1.jpg)

### Lesson Workspace Flow

![PyLearn Lesson Workspace Flow](docs/images/Lesson%20workspace%20flow.jpg)


## Technology and external services

| Component | Implementation | Responsibility |
| --- | --- | --- |
| Frontend | React 19, TypeScript, Vite, React Router | Student and staff interfaces |
| Editing | Monaco (`@monaco-editor/react`), Tiptap | Python editor and lesson content editing |
| Backend | Django 5.2, Django REST Framework | Authentication, permissions, learning APIs and grading |
| Database | PostgreSQL 17 in local Compose | Users, content, submissions, progress and AI usage |
| AI | OpenAI Python SDK | Exercise generation, quizzes, hints and lesson assistance |
| Execution | Judge0 CE through RapidAPI; optional configured local Piston/other Judge0 | Remote/isolated execution of submitted Python |
| Browser runtime | Pyodide assets | Browser-side Python runtime where used by the frontend |
| Deployment | Render, Gunicorn, WhiteNoise | Hosting, application server and static assets |
| Email | Django email backend; optional Resend integration | Account-related messages |
| Collaboration | Git/GitHub | Branches, review and delivery |

Provider credentials, quotas and service availability are not included in the repository.

## Repository layout

```text
backend/               Django project and Python dependencies
  accounts/            Email-based accounts, account settings, privacy and staff user APIs
  learning/            Content, practice, AI, quizzes, grading and Judge0 client
  config/              Django settings, URLs, frontend serving and email integration
  requirements.txt     Pinned Python dependencies
frontend/              React/TypeScript application and package lock
  public/pyodide/      Browser Python runtime assets (do not delete)
docs/                  Architecture, data model and learner workflow
scripts/               Windows setup/start scripts
compose.yaml           Local PostgreSQL service
build.sh               Render frontend/backend build
start.sh               Migrations and Gunicorn startup
render.yaml            Render web service and database blueprint
```

 Python virtual environments and caches are not source-of-truth files.

## Getting started on Linux

Prerequisites: Git, Python 3.12, Node.js 22, npm, Docker Engine with Compose, and access to any optional external AI/execution services.

```bash
git clone https://github.com/ghanshyam20/AI-assisted-python-learning-platform.git
cd AI-assisted-python-learning-platform

docker compose up -d db
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
# Edit backend/.env and replace SECRET_KEY with the generated value.
python manage.py check
python manage.py migrate
python manage.py runserver 8000
```

In another terminal:

```bash
cd AI-assisted-python-learning-platform/frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Django serves the API at `http://127.0.0.1:8000`. If frontend requests fail, check the frontend's API base URL configuration and Django CSRF/cookie settings before changing ports. Optional AI generation and Judge0 execution require valid provider credentials. Never commit `backend/.env`.

To create an administrator locally, run `python manage.py createsuperuser` from `backend/` with the virtual environment active.

## Getting started on Windows

Install Git, Python 3.12, Node.js 22, and Docker Desktop (Linux containers enabled). Open PowerShell in a writable folder:

```powershell
git clone https://github.com/ghanshyam20/AI-assisted-python-learning-platform.git
cd AI-assisted-python-learning-platform
docker compose up -d db
py -3.12 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
Copy-Item backend/.env.example backend/.env
# Edit backend/.env and generate a unique SECRET_KEY before continuing.
backend/.venv/Scripts/python.exe backend/manage.py check
backend/.venv/Scripts/python.exe backend/manage.py migrate
backend/.venv/Scripts/python.exe backend/manage.py runserver 8000
```

Open a second PowerShell window and run `cd frontend; npm ci; npm run dev`. The existing `scripts/setup-windows.ps1` and `scripts/start-windows.ps1` are included, but review their prerequisites and local configuration before relying on them; the supplied snapshot's setup script contains a malformed `cmd /c` line and should not be represented as verified.

## Environment configuration

`backend/config/settings.py` loads `backend/.env` using `python-dotenv`. The local PostgreSQL values in the supplied `.env.example` match `compose.yaml` (`python_learning`, port `5434`). **Change passwords for any shared or exposed environment**; these values are intended only for local development.

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Required Django signing key; generate a unique secret |
| `DEBUG`, `PRODUCTION` | Local/production behavior; production requires `DEBUG=False` |
| `ALLOWED_HOSTS` | Allowed hostnames, mandatory in production |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Local PostgreSQL connection |
| `DATABASE_URL` | Alternative database connection, used by Render when present |
| `FRONTEND_URL` | URL used in account-related links |
| `ADDITIONAL_CSRF_TRUSTED_ORIGINS` | Additional HTTPS origins for production CSRF checks |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | OpenAI access and model selection |
| `JUDGE0_RAPIDAPI_KEY` | Judge0 CE RapidAPI execution credentials |
| `PISTON_URL` | Optional local Piston execution endpoint |
| `JUDGE0_URL`, `JUDGE0_AUTH_TOKEN` | Optional alternative Judge0 endpoint configuration |
| `RESEND_API_KEY`, `DEFAULT_FROM_EMAIL`, `EMAIL_BACKEND` | Email integration |
| `AI_REQUESTS_PER_STUDENT_DAY`, `AI_REQUESTS_PROJECT_DAY` | AI request limits |

Never expose secrets through frontend `VITE_` variables, screenshots, Git commits or README examples.

## API reference

The following routes are declared in `backend/accounts/urls.py` and `backend/learning/urls.py`. Paths below are relative to the application host. HTTP methods, authorization and request bodies are defined by the respective DRF views; do not assume every endpoint accepts GET.

### Authentication, profile and privacy

| Route | Function |
| --- | --- |
| `/api/auth/csrf/` | Issue CSRF cookie |
| `/api/auth/register/`, `/api/auth/login/`, `/api/auth/logout/`, `/api/auth/me/` | Registration, session authentication and current user |
| `/api/auth/password-reset/`, `/api/auth/password-reset/confirm/` | Password recovery |
| `/api/auth/account/details/`, `/api/auth/account/password/` | Profile and password changes |
| `/api/auth/account/email-change/`, `/api/auth/account/email-change/confirm/` | Email change flow |
| `/api/auth/account/sessions/revoke/` | Revoke other sessions |
| `/api/auth/account/exports/` | Student data export |
| `/api/auth/account/privacy-requests/` | Privacy requests |
| `/api/auth/account/learning-data/erase/`, `/api/auth/account/delete/` | Learning-data erasure and account deletion |
| `/api/auth/manage/users/`, `/api/auth/manage/users/<id>/activity/` | Staff user management and activity |
| `/api/auth/manage/users/<id>/` | Staff user deletion |

### Learning, practice and AI

| Route | Function |
| --- | --- |
| `/api/learning/chapters/` | Published chapter/lesson listing |
| `/api/learning/lessons/<slug>/` | Lesson detail |
| `/api/learning/exercises/generate/` | Generate free-practice exercise |
| `/api/learning/exercises/history/` | Free-practice history |
| `/api/learning/exercises/<id>/hint/` | Exercise hint |
| `/api/learning/exercises/<id>/submit/` | Free-practice submission |
| `/api/learning/lessons/<slug>/ai/` | Lesson AI assistance |
| `/api/learning/lessons/<slug>/exercises/` | Lesson exercise pool |
| `/api/learning/lessons/<slug>/exercises/practice-again/` | Restart practice round |
| `/api/learning/lessons/<slug>/exercises/history/` | Lesson practice history |
| `/api/learning/lessons/<slug>/exercises/<slot>/variant/` | Exercise variant |
| `/api/learning/lessons/<slug>/exercises/<slot>/code/` | Saved code |
| `/api/learning/lessons/<slug>/exercises/<slot>/hint/` | Slot hint |
| `/api/learning/lessons/<slug>/exercises/<slot>/check/` | Check solution |
| `/api/learning/lessons/<slug>/exercises/<slot>/submit/` | Submit solution |
| `/api/learning/lessons/<slug>/quiz/` | Lesson quiz |
| `/api/learning/lessons/<slug>/quiz/history/` | Quiz history |
| `/api/learning/lessons/<slug>/quiz/<attempt_id>/questions/<number>/answer/` | Submit quiz answer |

Staff content management uses DRF router endpoints under `/api/learning/manage/chapters/`, `lessons/`, `pages/`, and `blocks/` (including detail routes). The viewsets enforce staff authorization. Django's own administration is under `/admin/`.

## AI and execution design

PyLearn's AI-related features include generated practice exercises, generated lesson quizzes, lesson tutor interaction, hints, code explanation/debugging assistance, and educational examples. The specific response and validation behavior is implemented across `learning/exercise_generator.py`, `lesson_quiz_generator.py`, `lesson_ai.py`, `exercise_validation.py` and related views. AI text is not treated as an authoritative grade.

The execution path in `learning/judge0_client.py` supports a configured local Piston endpoint, Judge0 through RapidAPI, or an alternative Judge0 endpoint. For RapidAPI, the current client uses a **5-second HTTP timeout**, **up to eight polling attempts**, and **0.5-second delays** between later polls. These are client-side bounds, not a guarantee of provider uptime or end-to-end response time. Student submissions are evaluated on the backend; see `assessment_grader.py`, `function_grading.py`, `grading_results.py` and `grading_schema.py`.

## Data model and workflows

`accounts.User` uses email as its login identifier. Learning models include `Chapter`, `Lesson`, `LessonPage`, `PageBlock`, `Exercise`, `ExerciseAttempt`, `StudentProgress`, `LessonExerciseProgress`, `LessonPracticeState`, `LessonQuizAttempt`, `LessonTutorMessage`, and `AIUsage`. Privacy requests are recorded separately. See [data model](docs/data-model.md) and [learner flow](docs/learner-flow.md). These diagrams are intentionally conceptual; migration files are the authoritative database schema.

## Testing and quality checks

The repository includes Django tests for account behavior, permissions, privacy, lesson content, quiz validation, exercise grading, submission history, Judge0 integration and regressions. From the backend virtual environment:

```bash
python manage.py check
python manage.py test accounts learning
python manage.py makemigrations --check --dry-run
```

Frontend:

```bash
cd frontend
npm ci
npm run lint
npm run build
```

Run these against a **local/test database**, not the production database. This handover documents test commands; it does not claim that every test was executed or passed in a fresh environment.

## Production deployment

`render.yaml` defines a Python web service and managed PostgreSQL database. `build.sh` installs frontend dependencies with `npm ci`, builds Vite, installs pinned Python requirements, copies frontend build assets into `backend/frontend_dist`, and runs Django `collectstatic`. `start.sh` runs migrations and starts Gunicorn with two workers and a 120-second worker timeout. Django serves the built React app and API from the same deployment, with WhiteNoise serving collected static assets.

Render requires production values for `ALLOWED_HOSTS`, `ADDITIONAL_CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL`, OpenAI/Judge0 credentials and any email integration in use. Never paste production credentials into repository files. A deployment from a Git branch can trigger a rebuild: review the target branch and Render auto-deploy settings before merging.

## Engineering problems and resolutions

| Problem encountered | Cause / diagnosis | Implemented response or current mitigation |
| --- | --- | --- |
| OpenAI returned 401 during generation | API key value contained trailing whitespace | Strip `OPENAI_API_KEY` before SDK use; keep secrets in environment configuration |
| Judge0 execution could hang or exceed web worker time | Network/polling delays with long request timeouts | Reduced RapidAPI HTTP timeout from 15s to 5s, poll count from 20 to 8, and interval from 0.75s to 0.5s |
| AI-generated quizzes could be malformed | Model output may violate expected question structure | Explicit validation of question count, four options, answer indices, explanations and duplicates in quiz-generation code |
| Student code may fail at runtime | Untrusted submissions can raise Python errors | Execute through isolated provider, capture execution results, and report errors instead of running submitted code inside Django |
| Grade/progress manipulation risk | Browser-side state is not trustworthy | Backend grading, submission records, authorization checks and persisted progress models |
| SPA routing can hide API 404s | React fallback may catch unknown paths | `config/urls.py` explicitly returns 404 for unknown `/api/...` routes before React fallback |
| Browser session requests need CSRF protection | Cookie-based authentication and separate local frontend origin | CSRF endpoint and `X-CSRFToken` handling; production HTTPS/cookie settings |

These are code-supported engineering notes and observed development issues.

## Operational limitations

AI requests and external code execution depend on third-party quotas, credentials and network availability. Generated material can be imperfect and should be reviewed. Production data deletion and migrations are consequential: use backups and a maintenance procedure. The supplied snapshot includes a Windows setup script with an apparent quoting error; follow the manual Windows steps above until that script is fixed and tested. Keep dependencies pinned for this final delivery rather than upgrading an already-working production environment without regression tests.

## Project handover

Before final submission, verify `git status`, run the backend/frontend checks, review secrets and tracked generated files, confirm the target branch and production configuration, and attach product demo recordings separately. Documentation updates alone do not require a production redeploy unless the hosting service is configured to deploy on every commit.
