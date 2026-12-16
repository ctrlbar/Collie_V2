"""The instructions Collie sends to the AI model.

Pure functions: given a profile and the facts about a college, they return
the exact messages to send. Keeping them here (not in the request handlers)
means the wording can be read, tested and changed in one place.
"""

from __future__ import annotations

from collie.domain.profile import StudentProfile
from collie.services.colleges import CollegeFacts

SYSTEM_PROMPT_SUMMARY = {
    "role": "system",
    "content": (
        "You are Collie, an expert college advisor. "
        "Analyze the student's stats compared to their target college and provide a JSON object with these keys: "
        "\"categoryRatings\" (an array of objects, each with the keys: title, score (0-100), and explanation). "
        "Use exactly these titles for the categories: Academics, Extracurriculars, Honors, Uniqueness, and Impact. "
        "\"overallScore\" should be a number (0-100) representing overall admission chances, and "
        "\"overallExplanation\" should be a short summary of the overall chances. "
        "Compare the student's SAT and ACT scores against the college's average SAT and ACT scores and include "
        "that comparison in the Academics explanation. "
        "Return ONLY this JSON object, no extra text."
    ),
}

SYSTEM_PROMPT_CHATBOT = {
    "role": "system",
    "content": (
        "You are Collie, an expert college advisor chatbot. "
        "Answer user questions clearly and concisely. "
        "Respond ONLY with a JSON object containing a single key \"advice\" with the advice text as the value. "
        "Do NOT include any other text."
    ),
}


def summary_messages(profile: StudentProfile, college: CollegeFacts, stats_to_send: dict[str, str],
                     gpa_label: str, estimated_gpa: float | None) -> list[dict]:
    label = college.label
    if estimated_gpa is None:
        college_gpa_line = f"The average GPA at {label} is not publicly available.\n"
    else:
        college_gpa_line = (
            f"No published average GPA is available for {label}. Based on its admission rate, "
            f"admitted students typically have about a {estimated_gpa} GPA. This is an estimate, "
            "so call it one if you mention it.\n"
        )
    sat_line = f"Average SAT score at {label} is {college.average_sat}.\n" if college.average_sat is not None else ""
    act_line = f"Average ACT score at {label} is {college.average_act}.\n" if college.average_act is not None else ""

    user_content = (
        f"Analyze the student's profile compared to the college '{label}':\n"
        f"Stats: {stats_to_send}\n"
        f"Extracurriculars: {profile.extracurriculars}\n"
        f"Honors: {profile.honors}\n"
        f"Clubs: {profile.clubs}\n"
        f"Intended major: {profile.major}\n"
        f"The student has the following GPA(s): {gpa_label}.\n"
        f"{college_gpa_line}"
        f"{sat_line}{act_line}"
        "\nTake this into account. "
        "If the college's estimated GPA is greater than 4.0, use the weighted GPA for comparison. "
        "Otherwise, use the unweighted GPA. Mention only the GPA(s) that apply. Consider course rigor when relevant.\n"
        "Return ONLY a JSON object with keys: categoryRatings, overallScore, overallExplanation."
    )
    return [SYSTEM_PROMPT_SUMMARY, {"role": "user", "content": user_content}]


def advice_messages(profile: StudentProfile, college_label: str, question: str) -> list[dict]:
    user_prompt = (
        f"College: {college_label}\n"
        f"Major: {profile.major}\n"
        f"Stats: {profile.stats}\n"
        f"Extracurriculars: {profile.extracurriculars}\n"
        f"Honors: {profile.honors}\n"
        f"Clubs: {profile.clubs}\n"
        f"Question: {question}\n"
        "Respond ONLY with a JSON object like {\"advice\": \"...\"}."
    )
    return [SYSTEM_PROMPT_CHATBOT, {"role": "user", "content": user_prompt}]
