# Collie: AI College Admissions Advisor

Collie is an iOS app that helps high-school students understand their chances of getting into a specific college for their intended major. Students enter their academic profile. Collie compares it with real admissions data and returns a category-by-category score, an overall estimate and specific advice on how to strengthen the application. A built-in chat lets students ask follow-up questions with that context already loaded.

> **Why not just use ChatGPT?** Collie collects structured input (GPA, test scores, APs, activities, major) up front. It grounds the model in official admissions data from the U.S. Department of Education's College Scorecard, and it keeps the conversation focused on admissions. Students get a consistent, comparable report instead of an open-ended chat.

## Features

- **Searchable college picker** covering about 2,400 U.S. colleges and universities.
- **Major and stat selection:** pick an intended major, then enter unweighted/weighted GPA plus at least one other stat (SAT, ACT, class rank, number of APs). The app validates each input.
- **Activities profile:** free-form extracurriculars, honors & awards, and clubs.
- **Admission report:**
  - Scores out of 100 for **Academics, Extracurriculars, Honors, Uniqueness and Impact**, each with an explanation
  - An overall admission estimate with a summary
  - A comparison of the student's SAT/ACT and GPA against the school's averages
- **Realistic caps:** the backend caps the AI's overall score by the school's real admit rate, so a highly selective school never shows an unrealistic estimate.
- **"Ask Collie" chat:** follow-up questions answered with the student's profile and target school already in context.
- **Saved reports:** keep past reports on the device and revisit them later.
- **Privacy-first consent:** a full-screen AI data-processing disclosure must be accepted before any data leaves the device (App Store Guidelines 5.1.1 and 5.1.2).

## Architecture

```mermaid
flowchart LR
    A[iOS app<br/>SwiftUI] -->|JSON over HTTPS| B[Flask API<br/>collie-backend]
    B -->|reads at startup| F[(data/colleges.json)]
    B -->|structured prompt| E[OpenAI<br/>gpt-4o-mini]
    E -->|JSON report| B
    B -->|scores + advice| A
    subgraph Offline data pipeline
      P[pipeline/] -->|admit rate, SAT/ACT| C[College Scorecard API]
    end
    P -->|builds| F
```

1. Ahead of time, the **data pipeline** downloads every school from the College Scorecard API, matches each college in the app's list to its official Scorecard ID, and writes `data/colleges.json`. See [College data pipeline](#college-data-pipeline).
2. The app sends the student's profile to the backend.
3. The backend looks the college up in `data/colleges.json` (no outside calls). No public source lists colleges' average GPAs, so it estimates one from the school's selectivity and tells the model it is an estimate.
4. A structured prompt asks the model to return strict JSON. The backend checks that the response has the required fields and number types before passing it on.
5. The overall score is capped by the school's selectivity band (`collie/domain/scoring.py`), then returned to the app.

Inside the backend, each request passes through three layers, each depending only on the ones below it:

| Layer | Folder | Job |
|---|---|---|
| API | `collie/api/` | Reads HTTP requests, checks input, applies rate limits, turns results and errors into JSON |
| Services | `collie/services/` | What Collie does: write a report, answer a question, look up a college. No Flask, no JSON |
| Domain | `collie/domain/`, `collie/prompts.py` | Pure rules: score caps, GPA choice, the student profile, the AI instructions |

The AI client and the college data are passed into `create_app()`, so tests run the real app with a small college list and a fake AI.

## Tech stack

| Layer | Technologies |
|---|---|
| iOS app | Swift, SwiftUI, `URLSession`, `UserDefaults` / `@AppStorage` |
| Backend | Python, Flask, Gunicorn, OpenAI Python SDK |
| Data pipeline | College Scorecard API, rapidfuzz |
| Hosting | Docker on Render |

## Project structure

```
Collie AI/                    SwiftUI app
  Collie_V2App.swift          App entry point and consent gate
  AIConsentView.swift         AI data-processing disclosure
  ContentView.swift           Onboarding, college, major and stats flow
  AdmissionChancesVIew.swift  Stat comparison against the school
  ResultView.swift            Full admission report
  GPTChatView.swift           "Ask Collie" chat
  SavedReport*.swift          Saved report model and screens
  function.swift              App state (AppData) and backend calls
  APIClient.swift             Shared request code: time limits, readable errors
  APIConfig.swift             Backend URL and optional app key
collie-backend/
  app.py                      Entry point: app = create_app()
  collie/api/                 HTTP layer: /v1 endpoints, original endpoints, shared errors and limits
  collie/services/            Reports, advice and college facts, independent of HTTP
  collie/domain/              Scoring rules and the student profile
  collie/prompts.py           The instructions sent to the AI
  collie/colleges.py          College data store, loaded from data/colleges.json
  collie/ai.py                OpenAI calls with a time limit and readable failures
  collie/errors.py            The one error format and its codes
  collie/logs.py              JSON request logs with request IDs, no student details
  data/colleges.json          Built college data (one entry per college in the app)
  pipeline/                   Offline jobs that build data/colleges.json
    scorecard.py              Download all schools from College Scorecard
    match.py                  Match the app's college list to Scorecard IDs
    build.py                  Combine everything into data/colleges.json
    overrides.json            Hand-checked matches
    match_review.csv          Matches a person should check
    collegedata_urls.json     The app's college list (CollegeData name → URL)
    collect_college_urls.py   One-off script that built that list
  docs/api-v1.md              The /v1 contract: fields, errors, limits, rules for changing it
  tests/                      pytest suite (no real network calls), incl. contract tests
  Dockerfile, Procfile        Deployment
```

## API

The app talks to **version 1** of the API. Full contract: [collie-backend/docs/api-v1.md](collie-backend/docs/api-v1.md).

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/v1/health` | Is the server up |
| `GET` | `/v1/colleges` | Every college the app offers, with its official ID and name |
| `GET` | `/v1/colleges/{id}` | A college's admit rate, average SAT/ACT and typical admitted profile |
| `POST` | `/v1/reports` | Full AI admission report (category scores + overall, and whether the score was capped) |
| `POST` | `/v1/advice` | Chat answer given the student's profile and a question |

Example request to `/v1/reports`:

```json
{
  "college_id": 145637,
  "major": "Computer Science",
  "stats": { "Unweighted GPA": "3.9", "Weighted GPA": "4.4", "SAT Score": "1520" },
  "extracurriculars": "Robotics captain, hackathon organizer",
  "honors": "AP Scholar with Distinction",
  "clubs": "Math club"
}
```

The original unversioned endpoints (`/all-colleges`, `/analyze/stats`, `/api/gpt-summary`, `/ask_advice`) still work, unchanged, for app versions already installed. `tests/test_legacy_contract.py` checks their responses and AI instructions match what they were before the backend was split into layers.

### Errors

Every failed request returns the same shape, with a message that is safe to show a student:

```json
{ "error": "The AI took too long to answer. Please try again.", "code": "ai_timeout", "request_id": "3f9c0a1b2c4d" }
```

| Code | Status | Meaning |
|---|---|---|
| `bad_request` | 400 | Missing or invalid input |
| `unauthorized` | 401 | Missing or wrong app key |
| `not_found` | 404 | No data for that college (or unknown path) |
| `too_large` | 413 | Request body over 16 KB |
| `rate_limited` | 429 | Too many requests from this device |
| `internal` | 500 | Unexpected server error (details only in the server log) |
| `ai_unavailable` / `ai_bad_response` | 502 | OpenAI failed, or replied with something unreadable |
| `ai_busy` | 503 | OpenAI rate limit |
| `ai_timeout` | 504 | OpenAI took longer than 20 s (one retry) |

`request_id` is also sent as the `X-Request-ID` header and appears on that request's log line. Logs are one JSON line per event: path, status, time taken, college ID and AI token counts. Request bodies, prompts and AI replies are never logged.

## Running locally

### Backend

Requires Python 3.11+ and a built `data/colleges.json` (see below).

```bash
cd collie-backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export OPENAI_API_KEY=...              # https://platform.openai.com
export COLLIE_API_KEY=...              # optional, see "Abuse protection" below
python app.py                           # serves on http://localhost:5000
```

Or with Docker:

```bash
docker build -t collie-backend collie-backend
docker run -p 10000:10000 -e OPENAI_API_KEY collie-backend
```

### Tests

The tests use a small made-up college list and replace OpenAI with a fake, so they need no API keys or network access. GitHub Actions runs the same checks on every push and pull request that touches the backend.

```bash
cd collie-backend
pip install -r requirements-dev.txt
ruff check .
pytest
```

### College data pipeline

The server never calls College Scorecard or CollegeData while answering a student. Instead these jobs build `data/colleges.json`, which is committed and shipped with the server. Run them from `collie-backend/` with `pip install -r requirements-dev.txt`:

```bash
COLLEGE_SCORECARD_API_KEY=... python -m pipeline.scorecard   # ~70 requests; free key: https://api.data.gov/signup
python -m pipeline.build                                      # writes data/colleges.json and pipeline/match_review.csv
```

Matching is careful rather than clever: exact names first (using the state in the CollegeData link when there is one), then main campuses, then close spellings only when one school clearly wins. Uncertain matches go to `pipeline/match_review.csv`; record a hand-checked answer in `pipeline/overrides.json` (`{"<college key>": <scorecard id or null>}`) and rebuild.

### iOS app

Requires Xcode 16+ and iOS 17.4+.

1. Open `Collie_V2.xcodeproj` in Xcode.
2. *(Optional)* To use a local backend, copy `Secrets.example.plist` to `Collie AI/Secrets.plist` (it is git-ignored) and set `BackendBaseURL` to `http://localhost:5000`. Without it, the app uses the hosted backend.
3. Choose a simulator and press **Run**.

## Abuse protection

The backend is public and every report costs OpenAI credits, so it limits use:

- **Rate limits per client IP:** 5/min and 40/day for reports, 10/min and 150/day for chat, 20/min and 200/day for stat lookups (via `flask-limiter`). Limits are kept in memory by default. Set `RATELIMIT_STORAGE_URI` (for example a Redis URL) if you run more than one worker.
- **Optional app key:** when `COLLIE_API_KEY` is set, the AI endpoints require a matching `X-API-Key` header. The app sends it from `CollieAPIKey` in `Secrets.plist`.
- **Input limits:** requests over 16 KB are rejected, and free-text fields are shortened before they go into a prompt.

## Privacy

Student data is sent only after the user accepts the in-app AI disclosure. The backend forwards it to OpenAI to generate the report and doesn't store it. Saved reports stay on the device in `UserDefaults`.

## Disclaimer

Collie's estimates are AI-generated guidance based on public admissions data. They are not a prediction or guarantee of any admissions decision.
