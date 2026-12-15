# REST API contract (v1)

Base path `/api/v1`. JSON success: `{"success":true,"message":"...","data":...}`. List tasks adds `meta: {total,page,perPage}`. Errors: `{"success":false,"error":{"code":"...","message":"..."}}`; Pydantic validation adds `details` with field and message. Use `Authorization: Bearer <JWT>` except for register/login/greeting/health. Swagger `/docs` enumerates paths, body and query parameter schemas (runtime uses the envelope documented here).

| Method & path | Body / query | Access | Success |
|---|---|---|---|
| POST /auth/register | name, email, password | Public | 201 token + user |
| POST /auth/login | email, password | Public | 200 token + user |
| GET /auth/me | — | authenticated | 200 user |
| GET /courses | — | authenticated; own courses | 200 list |
| POST /courses | name | authenticated | 201 course |
| GET /tasks | courseId, status, deadlineBefore, page, perPage, mine | student own; admin all unless mine=true | 200 paginated list |
| GET /tasks/{task_id} | — | owner or admin | 200 task |
| POST /tasks | TaskInput | authenticated; own course | 201 task |
| PUT /tasks/{task_id} | full TaskInput | owner or admin; course must belong to task owner | 200 task |
| DELETE /tasks/{task_id} | — | owner or admin | 200 null |
| GET /dashboard | — | authenticated; own tasks | 200 counts and up to 5 unfinished tasks |
| POST /tasks/{task_id}/breakdown | — | task owner | 201 suggestion |
| POST /study-plans | minutes: 15–480 | authenticated; own unfinished tasks | 201 suggestion |
| GET /suggestions | — | owner; saved only | 200 list |
| PUT /suggestions/{sid}/save | — | owner | 200 suggestion |
| DELETE /suggestions/{sid} | — | owner | 200 null |
| GET /monitoring | — | admin | 200 metrics and alerts |
| GET /health | — | Public | 200 status; 503 DB unavailable |
| GET /greeting | — | Public | 200 HTML |

TaskInput: title (3–150 characters), courseId (positive integer), description (0–2000 chars), deadline (ISO calendar date), priority (`low`, `medium`, `high`), status (`open`, `completed`). Required title/courseId/deadline; defaults description empty, priority medium, status open. Unknown fields rejected. Invalid course or cross-owner course: 404. Auth missing/invalid: 401. Cross-owner task/suggestion: 404 to avoid resource existence disclosure. Non-admin monitoring: 403. Duplicate email/course: 409. Invalid data: 400. Unsupported method: 405. Unhandled server error: 500; no stack traces returned.

Example (PowerShell `curl.exe`; replace IDs/token with values from your own demo):

```text
POST /api/v1/auth/login
{"email":"alice@example.test","password":"StudyFlowDemo123!"}
→ 200 {"success":true,"message":"Signed in","data":{"token":"<jwt>","user":{"id":1,"name":"Alice","email":"alice@example.test","role":"student"}}}

POST /api/v1/tasks
Authorization: Bearer <jwt>
{"title":"Prepare presentation","courseId":1,"deadline":"2026-12-17","priority":"high","status":"open"}
→ 201 {"success":true,"message":"Task created successfully","data":{"id":5,"ownerId":1,"courseId":1,"title":"Prepare presentation","description":"","deadline":"2026-12-17","priority":"high","status":"open"}}

GET /api/v1/tasks/5
→ 200 same task envelope
GET /api/v1/tasks?status=open&page=1&perPage=10
→ 200 list + pagination meta
PUT /api/v1/tasks/5  (same body, status completed)
→ 200 updated task
DELETE /api/v1/tasks/5
→ 200 {"success":true,"message":"Task deleted","data":null}
GET /api/v1/tasks/999999
→ 404 {"success":false,"error":{"code":"NOT_FOUND","message":"Task not found"}}
POST /api/v1/tasks with title x
→ 400 VALIDATION_ERROR with details
```

IDs are illustrative. For HW2-style tokens, seed then enable `ENABLE_HW2_MOCK_TOKENS=1` on local only. Tokens map to Alice, Bob, Admin. Two initial tasks each belong to Alice and Bob. The data persists in DB rather than resetting with server restart; this is the later term-project prototype. Do not enable compatibility tokens in a deployed app.
