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
