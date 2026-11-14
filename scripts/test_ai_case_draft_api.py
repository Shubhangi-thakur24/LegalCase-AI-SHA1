
import os
import json
import requests

BASE_URL = os.getenv(
    "BACKEND_URL",
    "http://127.0.0.1:8000"
)

# Set this to a valid access token for your backend.
ACCESS_TOKEN = os.getenv("ACCESS_TOKEN", "").strip()

ENDPOINT = f"{BASE_URL}/api/v1/cases/ai-draft"

payload = {
    "language": "en",
    "source_text": (
        "A property dispute between Party A and Party B "
        "concerning ownership of a residential property in Bhopal. "
        "Party A claims ownership based on a sale deed. "
        "Party B disputes the claim. The provided notes do not "
        "specify the court name, case number, filing date, "
        "or incident date."
    )
}

headers = {
    "Content-Type": "application/json"
}

if ACCESS_TOKEN:
    headers["Authorization"] = f"Bearer {ACCESS_TOKEN}"

print("=" * 60)
print("KANOONDRISHTI AI - AI CASE DRAFT API TEST")
print("=" * 60)
print(f"Endpoint: {ENDPOINT}")
print("Sending request...")

try:
    response = requests.post(
        ENDPOINT,
        headers=headers,
        json=payload,
        timeout=60
    )

    print(f"\nHTTP Status: {response.status_code}")

    try:
        result = response.json()
    except ValueError:
        print("Response is not valid JSON:")
        print(response.text)
        raise SystemExit(1)

    print("\nResponse:")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    if response.status_code == 200:
        required_fields = [
            "title",
            "description",
            "case_type",
            "court_name",
            "case_number",
            "parties",
            "facts",
            "legal_issues",
            "filing_date",
            "incident_date",
            "missing_fields",
            "warnings",
        ]

        missing = [
            field for field in required_fields
            if field not in result
        ]

        if missing:
            print(f"\nFAIL: Missing fields: {missing}")
            raise SystemExit(1)

        if not isinstance(result["title"], str) or not result["title"].strip():
            print("\nFAIL: Draft title is empty or invalid.")
            raise SystemExit(1)

        print("\nPASS: AI draft endpoint returned a valid draft.")
        print("PASS: Required response fields are present.")
        print("NOTE: Review the generated legal information manually.")

    elif response.status_code == 401:
        print("\nAUTH ERROR: Access token is missing or invalid.")

    elif response.status_code == 403:
        print("\nAUTH ERROR: Your account does not have permission.")

    elif response.status_code == 422:
        print("\nVALIDATION ERROR: Check the request payload/schema.")

    elif response.status_code == 429:
        print("\nRATE LIMIT: Wait before retrying.")

    elif response.status_code == 503:
        print("\nAI SERVICE ERROR: Check LLM_API_KEY, LLM_MODEL,")
        print("LLM_BASE_URL, provider billing and API compatibility.")

    else:
        print("\nFAIL: Unexpected HTTP status.")

    if response.status_code != 200:
        raise SystemExit(1)

except requests.exceptions.ConnectionError:
    print("\nCONNECTION ERROR: FastAPI is not reachable.")
    print("Start your backend and retry.")
    raise SystemExit(1)

except requests.exceptions.Timeout:
    print("\nTIMEOUT: The backend or AI provider took too long.")
    raise SystemExit(1)

except requests.exceptions.RequestException as exc:
    print(f"\nREQUEST ERROR: {exc}")
    raise SystemExit(1)
