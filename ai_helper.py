import os
from dotenv import load_dotenv
from google import genai

load_dotenv(override=True)

DEFAULT_MODEL = "gemini-3.5-flash-lite"


def get_api_key() -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or key == "YOUR_API_KEY_HERE":
        return ""
    return key


def check_ai_status() -> tuple[bool, str]:
    """Quick health check for the AI connector."""
    if not get_api_key():
        return False, "GEMINI_API_KEY is missing in your .env file."
    try:
        client = genai.Client(api_key=get_api_key())
        resp = client.models.generate_content(
            model=DEFAULT_MODEL,
            contents="Reply with the single word: OK",
        )
        if resp and resp.text:
            return True, f"Connected ({DEFAULT_MODEL})"
        return False, "Empty response from Gemini API."
    except Exception as e:
        return False, str(e)


def ask_labmate(prompt: str, context: str = "") -> str:
    api_key = get_api_key()
    if not api_key:
        return "⚠️ GEMINI_API_KEY is missing in your .env file. Add it and restart the app."

    system_instruction = (
        "You are LabMate AI, an interactive science laboratory instructor for university students. "
        "Explain practicals clearly, accurately, and step-by-step. "
        "Always distinguish real laboratory observations from simulated or expected outcomes."
    )

    full_prompt = f"{system_instruction}\n\n"
    if context.strip():
        full_prompt += f"Uploaded Practical Context:\n{context[:12000]}\n\n"
    full_prompt += f"Student Request:\n{prompt}"

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=DEFAULT_MODEL,
            contents=full_prompt,
        )
        return response.text or "No response text returned."
    except Exception as e:
        return f"⚠️ AI Error: {e}"