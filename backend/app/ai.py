import json
from typing import Any
from openai import OpenAI
from .config import settings


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if item is not None and str(item).strip()]


def _normalize_result(data: Any) -> dict:
    if not isinstance(data, dict):
        raise ValueError("The AI service returned an invalid analysis object.")

    try:
        score = int(float(data.get("score", 0)))
    except (TypeError, ValueError):
        score = 0

    roadmap = []
    raw_roadmap = data.get("roadmap", [])
    if isinstance(raw_roadmap, list):
        for item in raw_roadmap:
            if not isinstance(item, dict):
                continue
            actions = _string_list(item.get("actions"))
            roadmap.append({
                "timeframe": str(item.get("timeframe") or "Next steps"),
                "goal": str(item.get("goal") or "Continue building relevant skills"),
                "actions": actions,
            })

    return {
        "score": max(0, min(100, score)),
        "summary": str(data.get("summary") or "Your resume has been reviewed. Use the recommendations below to strengthen it."),
        "strengths": _string_list(data.get("strengths")),
        "improvements": _string_list(data.get("improvements")),
        "matched_skills": _string_list(data.get("matched_skills")),
        "missing_skills": _string_list(data.get("missing_skills")),
        "recommended_roles": _string_list(data.get("recommended_roles")),
        "roadmap": roadmap,
        "rewritten_bullets": _string_list(data.get("rewritten_bullets")),
    }


def classify_ai_error(exc: Exception) -> tuple[int, str]:
    """Convert provider failures into safe, actionable API messages."""
    status = getattr(exc, "status_code", None)
    code = getattr(exc, "code", None)
    body = getattr(exc, "body", None)
    provider_error = body.get("error", body) if isinstance(body, dict) else {}
    if isinstance(provider_error, dict):
        code = code or provider_error.get("code")
    message = str(exc).lower()

    if status == 429 and (
        code in {"insufficient_quota", "credit_balance_exhausted"}
        or "insufficient_quota" in message
        or "no credits remaining" in message
        or "credit balance" in message
    ):
        return (
            503,
            "AI analysis is unavailable because the OpenAI API account has no credits "
            "remaining. Add API credits or resolve the account spending limit, then "
            "try again. OPENAI_BILLING_REQUIRED",
        )
    if status == 429:
        return 429, "The AI service is receiving too many requests. Please wait a minute and try again."
    if status == 401:
        return 503, "The AI provider rejected the API key. Check OPENAI_API_KEY in the backend environment."
    if status == 404:
        return 503, "The configured AI model is unavailable to this API project. Check OPENAI_MODEL and model access."
    return 502, "The AI provider could not complete the resume analysis. Check the backend logs and API configuration."



def analyze_offline(resume_text: str, job_description: str | None = None) -> dict:
    """Provide a transparent, rule-based report when the AI provider has no quota."""
    import re

    text = resume_text.lower()
    job = (job_description or "").lower()
    skill_terms = [
        "python", "java", "javascript", "typescript", "react", "node.js",
        "sql", "postgresql", "mongodb", "aws", "azure", "docker", "kubernetes",
        "git", "excel", "power bi", "tableau", "machine learning", "data analysis",
        "communication", "leadership", "project management", "agile",
    ]
    found = [skill for skill in skill_terms if skill in text]
    requested = [skill for skill in skill_terms if skill in job]
    matched = [skill for skill in requested if skill in text]
    missing = [skill for skill in requested if skill not in text]

    strengths = []
    improvements = []
    if len(resume_text) >= 1200:
        strengths.append("Your resume contains enough detail for a meaningful first-pass review.")
    if any(section in text for section in ("experience", "employment", "work history")):
        strengths.append("Work experience is represented in the resume.")
    if any(section in text for section in ("education", "degree", "university")):
        strengths.append("Education or academic background is included.")
    if found:
        strengths.append("Technical or professional skills are explicitly listed: " + ", ".join(found[:8]) + ".")
    if re.search(r"\b\d+(?:\.\d+)?\s?%|\b\d+\s?(?:users|clients|customers|projects|years|months)\b", text):
        strengths.append("The resume includes measurable figures that can help demonstrate impact.")

    if not any(section in text for section in ("summary", "profile", "objective")):
        improvements.append("Add a short professional summary tailored to the role you want.")
    if not any(section in text for section in ("skills", "technologies", "technical skills")):
        improvements.append("Add a clearly labeled skills section with relevant tools and competencies.")
    if not re.search(r"\b\d+(?:\.\d+)?\s?%|\b\d+\s?(?:users|clients|customers|projects|years|months)\b", text):
        improvements.append("Where accurate, quantify achievements with outcomes, scale, time saved, or other measurable results.")
    if not any(section in text for section in ("experience", "employment", "work history")):
        improvements.append("Make relevant projects, internships, or employment experience easy to find.")
    if job_description and missing:
        improvements.append("Consider demonstrating these job-description skills where you genuinely have experience: " + ", ".join(missing[:8]) + ".")
    if not improvements:
        improvements.append("Tailor the wording and ordering of your strongest achievements to each application.")

    roles = []
    if any(term in text for term in ("python", "sql", "machine learning", "data analysis", "power bi")):
        roles.append("Data or analytics roles")
    if any(term in text for term in ("react", "javascript", "typescript", "html", "css")):
        roles.append("Frontend or web development roles")
    if any(term in text for term in ("aws", "azure", "docker", "kubernetes")):
        roles.append("Cloud or platform engineering roles")
    if not roles:
        roles.append("Roles aligned with your listed experience and skills")

    score = 40 + min(len(found) * 3, 18)
    score += 10 if any(x in text for x in ("experience", "employment", "work history")) else 0
    score += 8 if any(x in text for x in ("education", "degree", "university")) else 0
    score += 8 if re.search(r"\b\d+(?:\.\d+)?\s?%|\b\d+\s?(?:users|clients|customers|projects|years|months)\b", text) else 0
    score += 6 if any(x in text for x in ("summary", "profile", "objective")) else 0
    return {
        "score": min(score, 85),
        "summary": "Basic offline resume review only — AI analysis is unavailable because the OpenAI API account has no credits. This score is a simple checklist, not an AI assessment.",
        "strengths": strengths or ["Your resume text was extracted successfully and is ready for a more detailed review."],
        "improvements": improvements,
        "matched_skills": matched if job_description else found,
        "missing_skills": missing,
        "recommended_roles": roles,
        "roadmap": [
            {"timeframe": "First", "goal": "Strengthen resume structure", "actions": ["Add a concise role-focused summary.", "Make experience, education, and skills sections easy to scan."]},
            {"timeframe": "Next", "goal": "Show evidence of impact", "actions": ["Rewrite bullets to start with clear action verbs.", "Add only truthful metrics and outcomes where available."]},
            {"timeframe": "Then", "goal": "Target the desired role", "actions": ["Compare your skills with each job description.", "Address genuine skill gaps with projects or learning."]},
        ],
        "rewritten_bullets": [],
    }

def analyze_with_ai(resume_text: str, job_description: str | None = None) -> dict:
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured. Add it to backend/.env and restart the API.")

    client = OpenAI(api_key=settings.openai_api_key, timeout=90.0, max_retries=2)
    task = "Analyze the resume for general career readiness." if not job_description else "Compare the resume with the supplied job description."
    prompt = f'''You are a constructive, evidence-based career coach. {task}
Return ONLY a valid JSON object with these exact keys:
score (integer 0-100), summary (string), strengths (array of strings),
improvements (array of strings), matched_skills (array of strings),
missing_skills (array of strings), recommended_roles (array of strings),
roadmap (array of objects with timeframe, goal, actions array),
rewritten_bullets (array of strings).
Always include every key, even when an array is empty. Do not invent experience,
metrics, employers, skills, or credentials. Make suggestions specific and kind.
RESUME:
{resume_text}
JOB DESCRIPTION:
{job_description or "Not provided"}'''

    response = client.chat.completions.create(
        model=settings.openai_model,
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "Return accurate, structured career feedback as JSON."},
            {"role": "user", "content": prompt},
        ],
    )
    content = response.choices[0].message.content
    if not content:
        raise ValueError("The AI service returned an empty analysis.")
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError("The AI service returned malformed JSON.") from exc
    return _normalize_result(data)
