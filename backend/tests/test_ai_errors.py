from app.ai import classify_ai_error


class ProviderError(Exception):
    def __init__(self, status_code, code=None, body=None):
        super().__init__("provider request failed")
        self.status_code = status_code
        self.code = code
        self.body = body


def test_insufficient_quota_returns_billing_instructions():
    error = ProviderError(
        429,
        body={
            "error": {
                "message": "You have no credits remaining.",
                "type": "insufficient_quota",
                "code": "credit_balance_exhausted",
            }
        },
    )
    status, message = classify_ai_error(error)
    assert status == 503
    assert "no credits" in message.lower()
    assert "OPENAI_BILLING_REQUIRED" in message


def test_transient_rate_limit_is_not_misreported_as_billing():
    status, message = classify_ai_error(ProviderError(429, code="rate_limit_exceeded"))
    assert status == 429
    assert "wait" in message.lower()


def test_invalid_api_key_has_configuration_guidance():
    status, message = classify_ai_error(ProviderError(401))
    assert status == 503
    assert "OPENAI_API_KEY" in message


def test_unknown_provider_failure_does_not_leak_raw_details():
    status, message = classify_ai_error(ProviderError(500))
    assert status == 502
    assert "backend logs" in message


from app.ai import analyze_offline


def test_offline_review_returns_complete_report_without_ai_credentials():
    resume = """
    PROFESSIONAL SUMMARY
    Software developer with experience building web applications.
    EXPERIENCE
    Developed React applications and Python APIs for 12 projects.
    EDUCATION
    Bachelor of Computer Science
    SKILLS
    Python, React, JavaScript, SQL, Git
    """
    result = analyze_offline(resume, "React Python AWS SQL")
    assert 0 <= result["score"] <= 100
    assert result["strengths"]
    assert result["improvements"]
    assert result["roadmap"]
    assert "offline" in result["summary"].lower()
    assert "aws" in result["missing_skills"]
