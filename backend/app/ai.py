import json
from openai import OpenAI
from .config import settings

def analyze_with_ai(resume_text: str, job_description: str | None = None) -> dict:
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured. Add it to backend/.env.")
    client = OpenAI(api_key=settings.openai_api_key)
    task = "Analyze the resume for general career readiness." if not job_description else "Compare the resume with the supplied job description."
    prompt = f'''You are a constructive career coach. {task}
Return ONLY valid JSON with keys: score (integer 0-100), summary (string), strengths (array of strings), improvements (array of strings), matched_skills (array of strings), missing_skills (array of strings), recommended_roles (array of strings), roadmap (array of objects with timeframe, goal, actions array), rewritten_bullets (array of strings).
Be evidence-based, do not invent experience or credentials, and explain gaps kindly.
RESUME:\n{resume_text}\nJOB DESCRIPTION:\n{job_description or "Not provided"}'''
    response = client.chat.completions.create(model=settings.openai_model, temperature=0.2,
        response_format={"type": "json_object"}, messages=[{"role": "system", "content": "Return accurate, structured career feedback as JSON."}, {"role": "user", "content": prompt}])
    data = json.loads(response.choices[0].message.content or "{}")
    data["score"] = max(0, min(100, int(data.get("score", 0))))
    return data
