"""
Google Gemini AI integration module for evaluating business activities.
Uses the official google-genai Python SDK.
"""

import json
import os
import re
from google import genai
from google.genai import types
from google.genai.errors import APIError

# Allowed classification categories and AI capability names
VALID_CLASSIFICATIONS = {
    "suitable": "Suitable",
    "partially suitable": "Partially Suitable",
    "unsuitable": "Unsuitable",
}

VALID_CAPABILITIES = {
    "Prediction",
    "Recommendation",
    "Recognition",
    "Content Generation",
}


def build_consultant_prompt(
    department: str,
    activity: str,
    problem: str,
    current_process: str = "",
) -> str:
    """Build the structured AI business consultant prompt for Gemini."""
    process_text = current_process.strip() if current_process and current_process.strip() else "Not specified"

    return f"""You are an experienced AI business consultant.

Analyze the following business activity:

Department: {department}
Business Activity: {activity}
Business Problem: {problem}
Current Process: {process_text}

Your task is to evaluate whether Artificial Intelligence is appropriate for this activity.

Return your response in valid JSON with these fields:

{{
  "classification": "Suitable / Partially Suitable / Unsuitable",
  "reason": "Explain why this classification was selected",
  "recommended_capabilities": [
    {{
      "name": "Prediction / Recommendation / Recognition / Content Generation",
      "explanation": "Explain how this capability can help"
    }}
  ],
  "human_supervision": "Explain the role of human supervision",
  "risks_and_limitations": "Explain limitations and potential risks",
  "business_benefits": ["Benefit 1", "Benefit 2", "Benefit 3"],
  "implementation_suggestions": ["Suggestion 1", "Suggestion 2", "Suggestion 3"]
}}

Important rules:
- Do not recommend AI for every business activity.
- Classify activities honestly.
- Recognize activities that require human empathy, accountability, or professional judgment.
- Do not suggest replacing humans where human intervention is essential.
- Explain AI limitations clearly.
- Recommend only relevant AI capabilities.
- Return valid JSON without additional Markdown formatting."""


def _clean_json_text(raw_text: str) -> str:
    """Strip accidental Markdown code fences and isolate the JSON object."""
    cleaned = raw_text.strip()

    # Remove ```json ... ``` or ``` ... ``` wrappers if present
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip()

    # Fallback: extract substring from first '{' to last '}'
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]

    return cleaned


def _normalize_analysis_payload(data: dict) -> dict:
    """Validate and normalize the parsed JSON dictionary from Gemini."""
    if not isinstance(data, dict):
        raise ValueError("AI response is not a JSON object.")

    raw_classification = str(data.get("classification", "")).strip().lower()
    classification = VALID_CLASSIFICATIONS.get(raw_classification)
    if not classification:
        # Handle slight phrasing variations safely
        if "partial" in raw_classification:
            classification = "Partially Suitable"
        elif "unsuitable" in raw_classification or "not suitable" in raw_classification:
            classification = "Unsuitable"
        elif "suitable" in raw_classification:
            classification = "Suitable"
        else:
            raise ValueError(f"Invalid classification returned by AI: {raw_classification!r}")

    reason = str(data.get("reason", "")).strip()
    human_supervision = str(data.get("human_supervision", "")).strip()
    risks_and_limitations = str(data.get("risks_and_limitations", "")).strip()

    if not reason or not human_supervision or not risks_and_limitations:
        raise ValueError("AI response is missing required explanation fields.")

    # Normalize recommended capabilities list
    raw_caps = data.get("recommended_capabilities", [])
    capabilities = []
    if isinstance(raw_caps, list):
        for item in raw_caps:
            if isinstance(item, dict):
                cap_name = str(item.get("name", "")).strip()
                cap_explanation = str(item.get("explanation", "")).strip()
                if cap_name and cap_explanation:
                    capabilities.append(
                        {
                            "name": cap_name,
                            "explanation": cap_explanation,
                        }
                    )

    # Normalize business benefits and implementation suggestions lists
    raw_benefits = data.get("business_benefits", [])
    benefits = [str(b).strip() for b in raw_benefits if str(b).strip()] if isinstance(raw_benefits, list) else []

    raw_suggestions = data.get("implementation_suggestions", [])
    suggestions = (
        [str(s).strip() for s in raw_suggestions if str(s).strip()]
        if isinstance(raw_suggestions, list)
        else []
    )

    if not benefits or not suggestions:
        raise ValueError("AI response is missing business benefits or implementation suggestions.")

    return {
        "classification": classification,
        "reason": reason,
        "recommended_capabilities": capabilities,
        "human_supervision": human_supervision,
        "risks_and_limitations": risks_and_limitations,
        "business_benefits": benefits,
        "implementation_suggestions": suggestions,
    }


def analyze_business_opportunity(
    department: str,
    activity: str,
    problem: str,
    current_process: str = "",
) -> dict:
    """
    Call the Google Gemini API to evaluate a business activity for AI suitability.

    Returns a dictionary:
      - {"success": True, "data": {...}, "is_demo": False} on success
      - {"success": False, "error": "...", "api_unavailable": True/False} on failure
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        return {
            "success": False,
            "api_unavailable": True,
            "error": (
                "Gemini API key is not configured. Please add your GEMINI_API_KEY "
                "to the .env file, or use Demo Mode to preview an offline sample analysis."
            ),
        }

    model_name = os.getenv("GEMINI_MODEL", "gemini-flash-latest").strip() or "gemini-flash-latest"
    prompt = build_consultant_prompt(department, activity, problem, current_process)

    try:
        # Initialize official Google Gen AI client with a 30-second timeout
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=30000),
        )

        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.3,
            ),
        )

        if not response or not response.text:
            return {
                "success": False,
                "api_unavailable": True,
                "error": "Gemini returned an empty response. Please try again.",
            }

        cleaned_text = _clean_json_text(response.text)
        parsed_json = json.loads(cleaned_text)
        normalized_data = _normalize_analysis_payload(parsed_json)

        return {
            "success": True,
            "data": normalized_data,
            "is_demo": False,
        }

    except json.JSONDecodeError:
        return {
            "success": False,
            "api_unavailable": False,
            "error": (
                "Gemini returned a response that could not be parsed as valid JSON. "
                "Please try analyzing the activity again."
            ),
        }
    except APIError as exc:
        return {
            "success": False,
            "api_unavailable": True,
            "error": (
                f"Gemini API error ({exc.code or 'Request Failed'}): "
                "Unable to reach Gemini right now. Check your API key or try Demo Mode."
            ),
        }
    except TimeoutError:
        return {
            "success": False,
            "api_unavailable": True,
            "error": "The request to Gemini AI timed out. Please try again in a moment.",
        }
    except Exception as exc:
        return {
            "success": False,
            "api_unavailable": True,
            "error": (
                f"Unexpected error communicating with Gemini AI: {str(exc)}. "
                "You can check your connection or preview using Demo Mode."
            ),
        }


def get_demo_analysis(
    department: str,
    activity: str,
    problem: str,
    current_process: str = "",
) -> dict:
    """
    Generate a clearly labeled offline Demo Mode evaluation when Gemini API access
    is unavailable. Never presented as live Gemini output.
    """
    combined_text = f"{department} {activity} {problem} {current_process}".lower()

    unsuitable_keywords = [
        "firing", "layoff", "termination", "disciplinary", "counseling",
        "conflict", "mediation", "grievance", "physical", "repair", "surgery",
        "legal verdict", "ethics", "mental health", "negotiate salary", "funeral",
    ]
    suitable_keywords = [
        "forecast", "demand", "predict", "draft", "email", "summarize",
        "classify", "ticket", "faq", "chatbot", "invoice", "ocr", "scan",
        "recommend", "ad copy", "content", "social media", "report", "sentiment",
    ]

    if any(word in combined_text for word in unsuitable_keywords):
        data = {
            "classification": "Unsuitable",
            "reason": (
                f"In {department}, '{activity}' directly involves sensitive human judgment, "
                "interpersonal empathy, ethical accountability, or hands-on physical intervention. "
                "Using AI as the primary decision-maker here risks unfair outcomes, low trust, and compliance issues."
            ),
            "recommended_capabilities": [
                {
                    "name": "Content Generation",
                    "explanation": (
                        "If used at all, AI should only help draft neutral policy templates or "
                        "summarize background documentation for the human decision-maker—never make the decision."
                    ),
                }
            ],
            "human_supervision": (
                "Humans must retain 100% ownership of the decision, communication, and final accountability. "
                "AI must not score individuals, issue final notices, or automate sensitive interpersonal conversations."
            ),
            "risks_and_limitations": (
                "AI lacks genuine empathy, contextual moral reasoning, and legal accountability. "
                "Automated bias or tone-deaf outputs could cause severe reputational, legal, and employee-morale harm."
            ),
            "business_benefits": [
                "Reduces administrative prep work only if restricted to background note organization",
                "Protects organizational trust by keeping empathetic human leadership at the center",
                "Prevents costly compliance or ethical missteps from premature automation",
            ],
            "implementation_suggestions": [
                "Keep this activity human-led and establish clear policies prohibiting automated decisions.",
                "Use standard checklists and structured human review templates rather than AI scoring.",
                "Limit any digital tooling to secure record-keeping and scheduling support.",
            ],
        }
    elif any(word in combined_text for word in suitable_keywords):
        data = {
            "classification": "Suitable",
            "reason": (
                f"In {department}, '{activity}' centers on pattern recognition, structured data analysis, "
                "or repetitive text/content processing where AI excels at speed and consistency while managers review outputs."
            ),
            "recommended_capabilities": [
                {
                    "name": "Prediction",
                    "explanation": (
                        "Helps forecast trends, volume spikes, or expected outcomes from historical records "
                        "so managers can plan ahead."
                    ),
                },
                {
                    "name": "Content Generation",
                    "explanation": (
                        "Accelerates drafting summaries, structured reports, or first-pass responses "
                        "to reduce repetitive manual writing."
                    ),
                },
            ],
            "human_supervision": (
                "Managers should spot-check generated outputs, approve external communications or financial "
                "commitments, and monitor prediction accuracy monthly against real outcomes."
            ),
            "risks_and_limitations": (
                "AI accuracy depends heavily on clean historical data and can produce plausible-sounding "
                "errors (hallucinations) or stale forecasts during sudden market shifts."
            ),
            "business_benefits": [
                "Saves team hours spent on repetitive drafting, sorting, or manual spreadsheet checks",
                "Supports more consistent, data-informed planning and faster response times",
                "Frees staff to focus on high-value customer relationships and strategic decisions",
            ],
            "implementation_suggestions": [
                "Start with a small 2-week pilot on historical or non-critical tasks and measure error rates.",
                "Define a mandatory human sign-off step before any AI output reaches customers or leadership.",
                "Clean and standardize input data templates before integrating AI tools into daily workflows.",
            ],
        }
    else:
        data = {
            "classification": "Partially Suitable",
            "reason": (
                f"In {department}, '{activity}' combines repetitive information processing—where AI can save time—"
                "with contextual business judgment and stakeholder nuances that still require human oversight."
            ),
            "recommended_capabilities": [
                {
                    "name": "Recognition",
                    "explanation": (
                        "Can extract key details from documents, forms, or operational logs to reduce manual entry."
                    ),
                },
                {
                    "name": "Recommendation",
                    "explanation": (
                        "Can surface prioritized options or next-best actions for staff to review and approve."
                    ),
                },
            ],
            "human_supervision": (
                "Human managers must approve final decisions, handle exceptions and edge cases, "
                "and verify that AI suggestions align with company policy and customer context."
            ),
            "risks_and_limitations": (
                "AI may misinterpret unusual cases, incomplete process context, or unrecorded tribal knowledge. "
                "Over-reliance without review can introduce silent operational errors."
            ),
            "business_benefits": [
                "Cuts down manual preparation and information lookup time",
                "Improves consistency in how routine cases are triaged and documented",
                "Enhances decision-making by surfacing structured insights alongside human expertise",
            ],
            "implementation_suggestions": [
                "Deploy AI in 'copilot' mode to draft recommendations rather than executing actions automatically.",
                "Document clear escalation rules for exceptions that must go straight to a manager.",
                "Train staff on verifying AI outputs and collect feedback during a controlled pilot phase.",
            ],
        }

    return {
        "success": True,
        "data": data,
        "is_demo": True,
    }
