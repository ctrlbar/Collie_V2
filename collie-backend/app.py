import hmac
import os
from flask import Flask, request, jsonify
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from openai import OpenAI
from werkzeug.middleware.proxy_fix import ProxyFix
import requests
import json
from gpa_scraper import scrape_college_gpa
import random

app = Flask(__name__)
# Render (and most hosts) sit behind one proxy; trust its X-Forwarded-For so
# rate limits apply per client IP instead of to the proxy.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
# Reject oversized request bodies before they reach the OpenAI calls.
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

client = OpenAI()

# ---------------------------------------------------------------------------
# Abuse protection
#
# 1. Rate limits per client IP on every endpoint that calls OpenAI.
# 2. Optional shared app key: when COLLIE_API_KEY is set, requests to the AI
#    endpoints must send it in the X-API-Key header. Leave it unset until an
#    app build that sends the header is live, or older installs will break.
# 3. Free-text fields are truncated before they are put into a prompt.
# ---------------------------------------------------------------------------
def client_ip():
    # Render sits behind Cloudflare, which sets True-Client-IP / CF-Connecting-IP
    # to the real client address (and overwrites any value the client sends).
    # X-Forwarded-For on Render is appended to, not reset, so it can't be trusted.
    for header in ("True-Client-IP", "CF-Connecting-IP"):
        value = request.headers.get(header, "").strip()
        if value:
            return value
    return get_remote_address()


limiter = Limiter(
    client_ip,
    app=app,
    storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
)

APP_API_KEY = os.getenv("COLLIE_API_KEY")
PUBLIC_ENDPOINTS = {"get_all_colleges"}
MAX_FIELD_CHARS = 1500


@app.before_request
def require_app_key():
    if not APP_API_KEY or request.endpoint in PUBLIC_ENDPOINTS:
        return None
    sent = request.headers.get("X-API-Key", "")
    if not hmac.compare_digest(sent.encode(), APP_API_KEY.encode()):
        return jsonify({"error": "Unauthorized"}), 401
    return None


@app.errorhandler(429)
def rate_limited(e):
    return jsonify({"error": "Too many requests. Please try again in a little while."}), 429


@app.errorhandler(413)
def too_large(e):
    return jsonify({"error": "Request too large."}), 413


def clip(value, limit=MAX_FIELD_CHARS):
    """Truncate user-supplied text so prompts (and token costs) stay bounded."""
    if value is None:
        return ""
    return str(value)[:limit]


def clip_stats(stats):
    if not isinstance(stats, dict):
        return {}
    return {clip(k, 50): clip(v, 50) for k, v in list(stats.items())[:20]}

SYSTEM_PROMPT_SUMMARY = {
    "role": "system",
    "content": (
        "You are Collie, an expert college advisor. "
        "Analyze the student's stats compared to their target college and provide a JSON object with these keys: "
        "\"categoryRatings\" (an array of objects, each with the keys: title, score (0-100), and explanation). "
        "Use exactly these titles for the categories: Academics, Extracurriculars, Honors, Uniqueness, and Impact. "
        "\"overallScore\" should be a number (0-100) representing overall admission chances, and "
        "\"overallExplanation\" should be a short summary of the overall chances. "
        "Compare the student's SAT and ACT scores against the college's average SAT and ACT scores and include that comparison in the Academics explanation. "
        "Return ONLY this JSON object, no extra text."
    )
}


SYSTEM_PROMPT_CHATBOT = {
    "role": "system",
    "content": (
        "You are Collie, an expert college advisor chatbot. "
        "Answer user questions clearly and concisely. "
        "Respond ONLY with a JSON object containing a single key \"advice\" with the advice text as the value. "
        "Do NOT include any other text."
    )
}

COLLEGE_SCORECARD_API_KEY = os.getenv("COLLEGE_SCORECARD_API_KEY")

@app.route("/api/gpt-summary", methods=["POST"])
@limiter.limit("5 per minute; 40 per day")
def gpt_summary():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "No data received"}), 400

    college = clip(data.get("college"), 200) or None
    user_stats = clip_stats(data.get("user_stats")) or None
    extracurriculars = clip(data.get("extracurriculars", ""))
    honors = clip(data.get("honors", ""))
    clubs = clip(data.get("clubs", ""))
    major = clip(data.get("major", "N/A"), 200)
    # Fetch college ID and admission info (including SAT/ACT) early for prompt
    search_url = "https://api.data.gov/ed/collegescorecard/v1/schools"
    params = {
        "api_key": COLLEGE_SCORECARD_API_KEY,
        "school.name": college,
        "fields": "id",
        "per_page": 1
    }
    resp = requests.get(search_url, params=params)
    results = resp.json().get("results")
    if results:
        college_id = results[0].get("id")
        info_url = "https://api.data.gov/ed/collegescorecard/v1/schools"
        info_params = {
            "api_key": COLLEGE_SCORECARD_API_KEY,
            "id": college_id,
            "fields": "latest.admissions.admission_rate.overall,latest.admissions.sat_scores.average.overall,latest.admissions.act_scores.midpoint.cumulative"
        }
        info_resp = requests.get(info_url, params=info_params)
        info_data = info_resp.json().get("results", [{}])[0]
        admission_rate = info_data.get("latest.admissions.admission_rate.overall")
        raw_avg_sat = info_data.get("latest.admissions.sat_scores.average.overall")
        avg_sat = round(raw_avg_sat / 10) * 10 if raw_avg_sat is not None else None
        avg_act = info_data.get("latest.admissions.act_scores.midpoint.cumulative")
    else:
        admission_rate = None
        avg_sat = None
        avg_act = None


    if not college or not user_stats:
        return jsonify({"error": "Missing college or user_stats"}), 400

    uw_gpa_str = user_stats.get("Unweighted GPA")
    w_gpa_str = user_stats.get("Weighted GPA")

    try:
        unweighted_gpa = float(uw_gpa_str) if uw_gpa_str else None
    except ValueError:
        unweighted_gpa = None

    try:
        weighted_gpa = float(w_gpa_str) if w_gpa_str else None
    except ValueError:
        weighted_gpa = None

    try:
        scraped_gpa_result = scrape_college_gpa(college)
        scraped_gpa = scraped_gpa_result.get("gpa")
        scraped_gpa = float(scraped_gpa)
    except Exception as e:
        print(f"[DEBUG] scrape_college_gpa error or invalid GPA: {e}")
        scraped_gpa = None

    if scraped_gpa is None or (
        isinstance(scraped_gpa, str) and (
            "error" in scraped_gpa.lower() or
            "not found" in scraped_gpa.lower()
        )
    ):
        search_url = "https://api.data.gov/ed/collegescorecard/v1/schools"
        params = {
            "api_key": COLLEGE_SCORECARD_API_KEY,
            "school.name": college,
            "fields": "id,school.name",
            "per_page": 1
        }

        resp = requests.get(search_url, params=params)
        results = resp.json().get("results")
        if results:
            college_id = results[0].get("id")
            info_url = "https://api.data.gov/ed/collegescorecard/v1/schools"
            info_params = {
                "api_key": COLLEGE_SCORECARD_API_KEY,
                "id": college_id,
                "fields": "latest.admissions.admission_rate.overall"
            }

            info_resp = requests.get(info_url, params=info_params)
            info_data = info_resp.json().get("results", [{}])[0]
            admission_rate = info_data.get("latest.admissions.admission_rate.overall")

            if admission_rate is not None:
                if admission_rate < 0.15:
                    scraped_gpa = 4.2
                elif admission_rate < 0.40:
                    scraped_gpa = 4.0
                else:
                    scraped_gpa = 3.7
            else:
                scraped_gpa = "not publicly available"
        else:
            scraped_gpa = "not publicly available"

    if isinstance(scraped_gpa, str):
        try:
            scraped_gpa = float(scraped_gpa)
        except ValueError:
            scraped_gpa = "not publicly available"

    # === GPA Filtering Logic ===
    if isinstance(scraped_gpa, float):
        if scraped_gpa > 4.0:
            if weighted_gpa is not None:
                user_stats.pop("Unweighted GPA", None)
                gpa_to_use = f"Weighted GPA: {weighted_gpa} (on a 5.0 scale)"
            else:
                gpa_to_use = "Weighted GPA: unknown"
        else:
            if unweighted_gpa is not None:
                user_stats.pop("Weighted GPA", None)
                gpa_to_use = f"Unweighted GPA: {unweighted_gpa}"
            else:
                gpa_to_use = "Unweighted GPA: unknown"
    else:
        gpa_to_use = f"Unweighted GPA: {unweighted_gpa if unweighted_gpa is not None else 'unknown'}, " \
                     f"Weighted GPA: {weighted_gpa if weighted_gpa is not None else 'unknown'}"

        # Prepare SAT/ACT lines only if available
    sat_line = f"Average SAT score at {college} is {avg_sat}.\n" if avg_sat is not None else ""
    act_line = f"Average ACT score at {college} is {avg_act}.\n" if avg_act is not None else ""

    user_content = (
        f"Analyze the student's profile compared to the college '{college}':\n"
        f"Stats: {user_stats}\n"
        f"Extracurriculars: {extracurriculars}\n"
        f"Honors: {honors}\n"
        f"Clubs: {clubs}\n"
        f"Intended major: {major}\n"
        f"The student has the following GPA(s): {gpa_to_use}.\n"
        f"The average GPA at {college} is {scraped_gpa} (may be weighted or unweighted depending on source).\n"
        f"{sat_line}{act_line}"
        "\nTake this into account. "
        "If the college GPA is greater than 4.0, use the weighted GPA for comparison. "
        "Otherwise, use the unweighted GPA. Mention only the GPA(s) that apply. Consider course rigor when relevant.\n"
        "Return ONLY a JSON object with keys: categoryRatings, overallScore, overallExplanation."
    )

    messages = [
        SYSTEM_PROMPT_SUMMARY,
        {"role": "user", "content": user_content}
    ]

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            temperature=0,
            max_tokens=700,
        )
    except Exception as e:
        return jsonify({"error": f"OpenAI API error: {str(e)}"}), 500

    content = response.choices[0].message.content.strip()
    if content.startswith("```json") and content.endswith("```"):
        content = content[7:-3].strip()
    elif content.startswith("```") and content.endswith("```"):
        content = content[3:-3].strip()

    print("[DEBUG] GPT Response:\n", content)

    try:
        data = json.loads(content)
        if not all(k in data for k in ("categoryRatings", "overallScore", "overallExplanation")):
            raise ValueError("Missing required keys in GPT response")
        
        category_ratings = data["categoryRatings"]
        overall_score = data["overallScore"]
        overall_explanation = data["overallExplanation"]

        if not isinstance(category_ratings, list):
            raise ValueError("categoryRatings is not a list")

        for item in category_ratings:
            if not all(k in item for k in ("title", "score", "explanation")):
                raise ValueError("Missing keys in category rating item")
            if not isinstance(item["score"], (int, float)):
                raise ValueError("Score is not a number")

    except Exception as e:
        return jsonify({
            "error": f"Failed to parse GPT response JSON: {str(e)}",
            "raw_response": content
        }), 500

        # === Cap logic based on admission_rate ===
    final_score = overall_score

    # === Cap logic based on admission_rate with variability ===
    final_score = overall_score

    if admission_rate is not None:
        if admission_rate < 0.05:   # ultra-selective (Ivy/MIT/Stanford)
            cap = 5 + random.randint(0, 1)      # 5–6%
        elif admission_rate < 0.10: # very selective
            cap = 10 + random.randint(0, 3)     # 10–13%
        elif admission_rate < 0.20: # selective
            cap = 20 + random.randint(0, 5)     # 20–25%
        elif admission_rate < 0.40: # moderately selective
            cap = 40 + random.randint(0, 5)     # 40–45%
        else:                       # high admit rate, let GPT decide
            cap = None

        if cap is not None:
            final_score = min(overall_score, cap)
        # else: keep GPT's output as-is


            
    # Return capped or raw score
    return jsonify({
        "college": college,
        "categoryRatings": category_ratings,
        "overallScore": final_score,
        "overallExplanation": overall_explanation
    })

@app.route("/ask_advice", methods=["POST"])
@limiter.limit("10 per minute; 150 per day")
def ask_advice():
    data = request.get_json(silent=True) or {}
    college = clip(data.get("college", ""), 200)
    major = clip(data.get("major", ""), 200)
    user_stats = clip_stats(data.get("user_stats", {}))
    extracurriculars = clip(data.get("extracurriculars", ""))
    honors = clip(data.get("honors", ""))
    clubs = clip(data.get("clubs", ""))
    question = clip(data.get("question", ""))

    if not question:
        return jsonify({"error": "No question provided"}), 400

    user_prompt = (
        f"College: {college}\n"
        f"Major: {major}\n"
        f"Stats: {user_stats}\n"
        f"Extracurriculars: {extracurriculars}\n"
        f"Honors: {honors}\n"
        f"Clubs: {clubs}\n"
        f"Question: {question}\n"
        "Respond ONLY with a JSON object like {\"advice\": \"...\"}."
    )

    messages = [SYSTEM_PROMPT_CHATBOT, {"role": "user", "content": user_prompt}]

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            temperature=0.7,
            max_tokens=500,
        )
        content = response.choices[0].message.content.strip()

        if content.startswith("```json") and content.endswith("```"):
            content = content[7:-3].strip()
        elif content.startswith("```") and content.endswith("```"):
            content = content[3:-3].strip()

        advice_json = json.loads(content)
        if "advice" not in advice_json:
            raise ValueError("Missing 'advice' in GPT response")

        return jsonify(advice_json)

    except Exception as e:
        return jsonify({
            "error": f"Failed to process GPT response: {str(e)}",
            "raw_response": content if 'content' in locals() else ""
        }), 500

@app.route("/all-colleges", methods=["GET"])
@limiter.limit("60 per minute")
def get_all_colleges():
    try:
        with open("collegedata_urls_selenium.json") as f:
            college_data = json.load(f)
        college_names = list(college_data.keys())
        return jsonify(college_names)
    except Exception as e:
        return jsonify({"error": f"Failed to load colleges: {str(e)}"}), 500

@app.route("/analyze/stats", methods=["POST"])
@limiter.limit("20 per minute; 200 per day")
def analyze_stats():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "No data received"}), 400

    college_name = clip(data.get("college"), 200) or None
    user_stats = clip_stats(data.get("user_stats")) or None

    if not college_name or not user_stats:
        return jsonify({"error": "Missing college name or user stats"}), 400

    search_url = "https://api.data.gov/ed/collegescorecard/v1/schools"
    params = {
        "api_key": COLLEGE_SCORECARD_API_KEY,
        "school.name": college_name,
        "fields": "id,school.name",
        "per_page": 1
    }

    resp = requests.get(search_url, params=params)
    if resp.status_code != 200:
        return jsonify({"error": "Failed to fetch college info"}), 500

    results = resp.json().get("results")
    if not results:
        return jsonify({"error": f"College '{college_name}' not found"}), 404

    college_id = results[0].get("id")
    info_url = "https://api.data.gov/ed/collegescorecard/v1/schools"
    info_params = {
        "api_key": COLLEGE_SCORECARD_API_KEY,
        "id": college_id,
        "fields": "latest.admissions.admission_rate.overall,latest.admissions.sat_scores.average.overall,latest.admissions.act_scores.midpoint.cumulative"
    }

    info_resp = requests.get(info_url, params=info_params)
    if info_resp.status_code != 200:
        return jsonify({"error": "Failed to fetch admission data"}), 500

    info_data = info_resp.json().get("results", [{}])[0]
    admission_rate = info_data.get("latest.admissions.admission_rate.overall")
    print(f"[DEBUG] College: {college_name}, Admission rate: {admission_rate}")
    raw_avg_sat = info_data.get("latest.admissions.sat_scores.average.overall")
    avg_sat = round(raw_avg_sat / 10) * 10 if raw_avg_sat is not None else None
    avg_act = info_data.get("latest.admissions.act_scores.midpoint.cumulative")


    estimated_gpa = None
    estimated_sat = avg_sat
    estimated_act = avg_act
    expected_class_rank_percentile = None
    expected_num_aps = None

    if admission_rate is not None:
        if admission_rate < 0.15:
            estimated_gpa = 4.2
            estimated_sat = estimated_sat or 1450
            expected_class_rank_percentile = "top 5%"
            expected_num_aps = "10+"
        elif admission_rate < 0.40:
            estimated_gpa = 4.0
            estimated_sat = estimated_sat or 1300
            expected_class_rank_percentile = "top 10–20%"
            expected_num_aps = "6–9"
        else:
            estimated_gpa = 3.7
            estimated_sat = estimated_sat or 1150
            expected_class_rank_percentile = "top 30–40%"
            expected_num_aps = "3–5"
    else:
        estimated_gpa = "unknown"
        estimated_sat = estimated_sat or "unknown"
        expected_class_rank_percentile = "unknown"
        expected_num_aps = "unknown"

    response = {
        "college": college_name,
        "college_id": college_id,
        "admission_rate": admission_rate,
        "average_sat": avg_sat,
        "average_act": avg_act,
        "estimated_gpa_based_on_selectivity": estimated_gpa,
        "expected_class_rank_percentile": expected_class_rank_percentile,
        "expected_num_aps": expected_num_aps,
        "used_fallback_sat": avg_sat is None,
        "user_stats": user_stats,
        "message": "See your results below!"
    }

    return jsonify(response)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))

