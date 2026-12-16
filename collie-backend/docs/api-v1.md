# Collie API v1

The contract between the Collie app and its server. App versions from this
release on call these paths; the original unversioned paths (`/all-colleges`,
`/analyze/stats`, `/api/gpt-summary`, `/ask_advice`) still answer exactly as
before for installed older versions.

## Rules for changing v1

- **Allowed:** adding a new endpoint, adding a field to a response, accepting a new optional request field.
- **Not allowed:** removing or renaming a field, changing a field's type or meaning, making an optional request field required.
- A change that isn't allowed goes in `/v2`, while `/v1` keeps working until no supported app version uses it.

`tests/test_v1.py` checks these shapes; `tests/test_legacy_contract.py` checks the original paths are unchanged.

## Common behaviour

- Request and response bodies are JSON. Bodies over 16 KB are rejected (`413`).
- When the server has `COLLIE_API_KEY` set, `POST` endpoints need it in the `X-API-Key` header. `GET /v1/colleges` and `GET /v1/health` never do.
- Every response has an `X-Request-ID` header. Send your own (8–64 letters, digits or dashes) to tie app logs to server logs.
- Errors always look like this (codes are listed in the [README](../../README.md#errors)):

  ```json
  { "error": "Readable message for the student.", "code": "bad_request", "request_id": "3f9c0a1b2c4d" }
  ```

- Text fields are cut to their limit rather than rejected: `extracurriculars`, `honors`, `clubs`, `question` 1,500 characters; `major`, `college_key` 200; each stat name and value 50. A wrong type (a number where text is expected) is rejected with `400` and a message naming the field.

## Choosing a college

Requests that are about a college take one of:

| Field | Type | Meaning |
|---|---|---|
| `college_id` | integer | College Scorecard ID from `GET /v1/colleges`. Preferred. An unknown ID is `404`. |
| `college_key` | string | The college's `key` from `GET /v1/colleges` (or older saved text). An unknown key is allowed: the answer is written without school-specific numbers. |

## `GET /v1/health`

`200 {"status": "ok", "colleges": 2427}`. No rate limit. For uptime checks.

## `GET /v1/colleges`

Every college the app can offer, in display order.

```json
{ "colleges": [
  { "id": 236948, "key": "university of washington (University-of-Washington)",
    "name": "University of Washington-Seattle Campus", "city": "Seattle", "state": "WA", "has_data": true },
  { "id": null, "key": "bethel university (Bethel-University)",
    "name": "bethel university", "city": null, "state": null, "has_data": false }
] }
```

`has_data: false` (and `id: null`) means the college couldn't be matched to official data with confidence. Reports for it still work, without school numbers.

## `GET /v1/colleges/{id}`

```json
{ "college": { "id": 236948, "key": "…", "name": "University of Washington-Seattle Campus",
               "city": "Seattle", "state": "WA", "has_data": true },
  "admission_rate": 0.43, "average_sat": 1380, "average_act": 31,
  "expected_profile": { "gpa": 3.7, "class_rank_percentile": "top 30–40%", "num_aps": "3–5" } }
```

`average_sat`, `average_act` and `admission_rate` may be `null`. `expected_profile` is an estimate from selectivity, `null` if the admission rate is unknown.

## `POST /v1/reports`

Request (`stats` needs at least one entry, at most 20; values are text or numbers):

```json
{ "college_id": 243744,
  "stats": { "Unweighted GPA": "3.9", "Weighted GPA": "4.4", "SAT Score": "1520" },
  "major": "Computer Science",
  "extracurriculars": "Robotics captain", "honors": "AP Scholar", "clubs": "Math club" }
```

Response:

```json
{ "college": { "id": 243744, "key": "…", "name": "Stanford University", "has_data": true },
  "overall": { "score": 5, "explanation": "…", "capped_by_selectivity": true },
  "categories": [ { "title": "Academics", "score": 82, "explanation": "…" }, … ] }
```

`capped_by_selectivity` is `true` when the school's admission rate lowered the AI's score (see `collie/domain/scoring.py`). Errors specific to this endpoint: `ai_timeout` (504), `ai_busy` (503), `ai_unavailable` / `ai_bad_response` (502).

## `POST /v1/advice`

Request: the college fields, an optional profile (`stats`, `major`, `extracurriculars`, `honors`, `clubs`) and a required `question`.

Response: `{"advice": "…"}`. Same AI errors as reports.

## Rate limits (per device)

Shared between each v1 path and its original path, so switching doesn't double the allowance.

| Operation | Limit |
|---|---|
| Reports | 5 per minute, 40 per day |
| Advice | 10 per minute, 150 per day |
| College numbers | 20 per minute, 200 per day |
| College list | 60 per minute |
