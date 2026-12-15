# StudyFlow AI — design and requirements traceability

Based on StudyFlow Proposal, pp. 2–3; HW2 API prototype brief; HW3 presentation template; Term Project Rubric. The design below describes the supplied implementation, not a verified deployment. Test limitations are listed in TEST_REPORT.md.

## Problem and use cases
University students need one place to track assignments, deadlines and realistic study sessions. The project aims to reduce missed deadlines and make large tasks easier to start.

| ID | Actor and goal | Main steps | Alternative / error path | Result | Requirement |
|---|---|---|---|---|---|
| UC1 | Student — create assignment | Sign in; add/select course; enter title, deadline, priority; submit | Invalid fields → 400 with details; foreign course → 404 | Task persisted and displayed | FR-01,02,05 |
| UC2 | Student — manage work | Open dashboard, filter by course/status/date, edit task or mark completed; delete if needed | Missing task/other student's ID → 404; invalid input → 400 | Updated task or removal; counts refreshed | FR-03,04,05,09 |
| UC3 | Student — break down an assignment | Select own task; backend calls Gemini; validates 2–6 steps; student chooses save or discard | Bad JSON, timeout, absent key → labeled deterministic fallback; unauthorized → 404 | Optional suggestion; original task untouched | FR-06,08,10 |
| UC4 | Student — plan a study session | Choose time budget; backend reads unfinished tasks; requests Gemini; validates IDs and total time; save or discard | No tasks/invalid budget → 400; bad AI output → labeled fallback | A bounded optional study plan | FR-07,08,10 |
| UC5 | Administrator/team — receive operational alert | Independent monitor samples API, database and metric windows; evaluates rules; sends Telegram alert; admin opens monitoring UI | Delivery failure logged/stored as undelivered; retry when configured; DB outage logged even if not persisted | Alert with value, threshold and response steps | Proposal §4; rubric |

## Architecture and tradeoffs
Layered modular monolith: same-origin React UI → FastAPI REST endpoints → SQLAlchemy ORM → PostgreSQL (SQLite only for local/testing). AIService calls Gemini from the backend. Monitoring is a separate worker sharing the DB and polling API health, allowing checks when the API is offline. Telegram sends external notifications. Environment variables hold credentials.

| Alternative | Strength | Weakness | Decision |
|---|---|---|---|
| Single FastAPI + separate monitor | Simple deployment and development; explicit API boundary | API and database remain single points of failure; no horizontal scaling design | Selected for team/time scope |
| Microservices per feature | Independent deployments and scaling | More networks, auth, observability and operational complexity | Not selected |
| Browser-only app with local storage | Quick prototype | No reliable server-side authorization or shared database | Rejected for final requirements |
| SQLite only | Easy local setup, persistent | Concurrency limitations; proposal specified PostgreSQL | Development/test fallback; PostgreSQL final target |
| Direct browser Gemini request | Less backend code | Exposes secret and bypasses server validation | Rejected |

## Components, state, behavior, coupling and cohesion
| Component | State maintained | Behavior / dependency |
|---|---|---|
| React App | Session token, tasks/courses, forms, filters, selected suggestion | Renders views, calls REST API, refreshes dashboard; no direct DB or AI key |
| FastAPI routes | Request/response context, no persistent in-memory task list | Validates DTOs, enforces user/ownership, orchestrates ORM and AI |
| security.py | JWT signing secret; no stored plaintext credentials | Hash/verify password, sign and validate JWT, load role from DB |
| db.py | ORM entities and persistent records | Constraints, relationships, sessions and metrics |
| AIService | Optional injected HTTP client | Calls Gemini; validates schemas and plan IDs/budget; fallback |
| Monitor | Current incident set, consecutive failed checks | Polls health/DB, aggregates metric windows, emits and stores alerts; injected sender supports tests |

Cohesion: modules group related responsibilities (security, schemas, AI and monitoring). Coupling: UI depends on HTTP contract, not SQL or Gemini; external senders are injectable. FastAPI routes directly orchestrate ORM sessions, so route/business logic and DB models remain coupled; repository/service separation would improve scalability. SOLID: SRP is supported by focused modules; OCP is partially supported by adding rules and validators; DIP is partially supported by injected AI HTTP client and monitor sender; ISP/LSP are not claimed as fully demonstrated because there is no substantial interface/inheritance hierarchy. Diagram class names reflect actual code, and functions are shown as module operations rather than invented classes.

## Database
users 1:N courses; users 1:N tasks; courses 1:N tasks; users 1:N suggestions; tasks 0..1:N suggestions (study plans have no single task FK); metrics and alerts are independent operational records. `tasks(course_id, owner_id)` references `courses(id, owner_id)` to prevent attaching tasks to another user's course. Unique email and unique course name per owner; status/priority/role/kind/source check constraints; foreign keys and indexed owner/deadline and metric/time. Passwords stored as salted PBKDF2 hashes. Deadlines stored as ISO date strings validated by Pydantic. Suggestions store validated JSON as text and saved state. IDs and relationships are enforced by SQLAlchemy-created DB schema; no migrations in this prototype. Metrics capture request time, error and AI results; no sensitive task contents in alert messages.

## AI feature
Gemini Flash is chosen because the proposal selected it for structured task planning; external API avoids hosting a model. Inputs are task title, description, deadline and priority (no credentials). Students should avoid sensitive personal content; these task fields are sent to an external AI provider when enabled. Backend requests JSON, validates Pydantic schema, step count, integer duration, known task IDs and total study budget. On missing key, HTTP failure, timeout, malformed response or failed checks, a clearly labeled rule-based suggestion is returned and persisted as unsaved; the original assignment remains unchanged. Student may save or discard. Rule-based suggestions are not claimed as live AI. Evaluation: offline contract tests with synthetic outputs (see report); run five live cases using scripts/live_ai_eval.py and report measured validity and latency, not assumed accuracy.

## Monitoring and response runbook
Default checks every 60 seconds (proposal). All metrics are aggregated; no student identity in Telegram messages. Admin view refreshes on request. Worker deduplicates active incidents in memory and retries failed delivery when keys are configured.

| Category | Metric | Threshold | Reason | Response |
|---|---|---|---|---|
| System | Backend health | 3 consecutive failed checks | Avoid alert on a transient outage | Check API process/network; restart if needed |
| System | Server errors | >=5 in 5 min | Repeated 5xx suggest broken requests | Inspect logs, reproduce endpoint, fix and verify |
| System | Mean API latency | >3000 ms in 5 min, >=10 requests | Sustained slow UX; sample minimum avoids noisy alerts | Inspect DB/external calls, profile slow route |
| System | Database health | 2 consecutive failed checks | DB loss affects all stored tasks | Check database service, connection and credentials |
| AI | AI failures | >=3 in 10 min | Repeated fallback suggests key/quota/provider issue | Check provider/config/output validation; verify fallback |
| Business | Overdue open tasks | >=5 across demo system | Signals missed deadlines and potential workflow problem | Review deadline workflow; avoid exposing student data |

The additional business metric is a design choice to meet the rubric's system/business/AI coverage; it was not specified in the original proposal. The alert contains metric, observed value, threshold and action. When DB is unavailable, worker can still send Telegram but cannot persist the alert until storage returns; logs are the evidence. Threshold live demo: create five clearly labeled synthetic overdue assignments using the API, wait for worker poll, show actual Telegram receipt and recorded delivery status. Cleanup and wait for reset. Do not claim real delivery until verified.

## Requirements coverage
FR-01 register/login; FR-02 create task; FR-03 edit/delete/complete; FR-04 dashboard; FR-05 authorization and composite FK; FR-06 breakdown; FR-07 plan; FR-08 save/discard; FR-09 filters; FR-10 safe labeled fallback. All have corresponding code paths. Live external verification and browser check are pending. Term rubric must-have rule caps at 50 if a required component fails in demo; use the final checklist in DEMO.md.
