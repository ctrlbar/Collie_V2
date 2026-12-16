import hmac
import json
import os
from pathlib import Path

from flask import Flask, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from openai import OpenAI
from werkzeug.middleware.proxy_fix import ProxyFix

from collie.colleges import College, CollegeStore
from collie.domain import scoring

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

# College data is built ahead of time (see pipeline/) and loaded once here.
# No request calls College Scorecard or CollegeData.
COLLEGES_PATH = os.getenv("COLLIE_COLLEGES_PATH", str(Path(__file__).parent / "data" / "colleges.json"))
COLLEGES = CollegeStore.from_file(COLLEGES_PATH)


def find_college(data: dict) -> College | None:
    """The college a request is about: by `college_id` if sent, else by the `college` text."""
    college_id = data.get("college_id")
    if isinstance(college_id, int) and not isinstance(college_id, bool):
        return COLLEGES.find(college_id=college_id)
    return COLLEGES.find(key=clip(data.get("college"), 200))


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

    if not college or not user_stats:
        return jsonify({"error": "Missing college or user_stats"}), 400

    # An unknown or unmatched college still gets a report, just without
    # school-specific numbers (and so without a selectivity cap).
    found = find_college(data)
    if found and found.has_data:
        college_label = found.display_name
        admission_rate = found.admission_rate
        avg_sat = scoring.round_sat(found.sat_avg)
        avg_act = found.act_mid
    else:
        college_label = college.rsplit(" (", 1)[0]
        admission_rate = avg_sat = avg_act = None

    unweighted_gpa = scoring.parse_gpa(user_stats.get("Unweighted GPA"))
    weighted_gpa = scoring.parse_gpa(user_stats.get("Weighted GPA"))

    # There is no public source of colleges' average GPA, so estimate one from
    # the school's selectivity and tell the model it is an estimate.
    estimated_gpa = scoring.estimate_average_gpa(admission_rate)

    gpa_choice = scoring.choose_gpa_for_comparison(estimated_gpa, unweighted_gpa, weighted_gpa)
    if gpa_choice.drop_key:
        user_stats.pop(gpa_choice.drop_key, None)
    gpa_to_use = gpa_choice.label
    if estimated_gpa is None:
        college_gpa_line = f"The average GPA at {college_label} is not publicly available.\n"
    else:
        college_gpa_line = (
            f"No published average GPA is available for {college_label}. Based on its admission rate, "
            f"admitted students typically have about a {estimated_gpa} GPA. This is an estimate, "
            "so call it one if you mention it.\n"
        )

    # Prepare SAT/ACT lines only if available
    sat_line = f"Average SAT score at {college_label} is {avg_sat}.\n" if avg_sat is not None else ""
    act_line = f"Average ACT score at {college_label} is {avg_act}.\n" if avg_act is not None else ""

    user_content = (
        f"Analyze the student's profile compared to the college '{college_label}':\n"
        f"Stats: {user_stats}\n"
        f"Extracurriculars: {extracurriculars}\n"
        f"Honors: {honors}\n"
        f"Clubs: {clubs}\n"
        f"Intended major: {major}\n"
        f"The student has the following GPA(s): {gpa_to_use}.\n"
        f"{college_gpa_line}"
        f"{sat_line}{act_line}"
        "\nTake this into account. "
        "If the college's estimated GPA is greater than 4.0, use the weighted GPA for comparison. "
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

        if not isinstance(overall_score, (int, float)) or isinstance(overall_score, bool):
            raise ValueError("overallScore is not a number")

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

    # Cap the AI's estimate by how selective the school really is.
    final_score = scoring.cap_overall_score(overall_score, admission_rate)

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
    found = find_college(data)
    college = found.display_name if found else clip(data.get("college", ""), 200)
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
    return jsonify(COLLEGES.keys())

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

    found = find_college(data)
    if not found or not found.has_data:
        return jsonify({"error": f"College '{college_name}' not found"}), 404

    college_id = found.id
    admission_rate = found.admission_rate
    avg_sat = scoring.round_sat(found.sat_avg)
    avg_act = found.act_mid

    profile = scoring.expected_profile(admission_rate)
    if profile:
        estimated_gpa = profile.gpa
        expected_class_rank_percentile = profile.class_rank_percentile
        expected_num_aps = profile.num_aps
    else:
        estimated_gpa = "unknown"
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

