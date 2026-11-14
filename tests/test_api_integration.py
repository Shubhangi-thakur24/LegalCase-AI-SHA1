
import json
import getpass
from pathlib import Path

import requests

BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 30

session = requests.Session()
results = []


def record(name, passed, details=""):
    results.append((name, passed))
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name}")
    if details:
        print(f"       {details}")


def request_json(method, path, **kwargs):
    try:
        response = session.request(
            method,
            f"{BASE_URL}{path}",
            timeout=TIMEOUT,
            **kwargs,
        )
        return response
    except requests.RequestException as exc:
        print(f"Request error: {exc}")
        return None


def show_response(response):
    if response is None:
        print("No response received.")
        return

    print(f"HTTP {response.status_code}")
    try:
        print(json.dumps(response.json(), indent=2)[:4000])
    except ValueError:
        print(response.text[:2000])


def main():
    print("=" * 60)
    print("KANOONDRISHTI AI - API INTEGRATION TEST")
    print("=" * 60)

    # 1. Backend health
    for path, name in [
        ("/health", "Backend health"),
        ("/health/db", "Database health"),
    ]:
        response = request_json("GET", path)
        passed = response is not None and response.status_code == 200
        record(
            name,
            passed,
            f"HTTP {response.status_code}" if response is not None else "",
        )
        if response is not None:
            show_response(response)

    # 2. Authentication
    print("\n--- Authentication ---")
    email = input("Test account email: ").strip()
    password = getpass.getpass("Account password: ")
    full_name = input("Full name (optional): ").strip()

    if not email or not password:
        record("Authentication inputs", False, "Email/password missing.")
        return print_summary()

    # Try registration first. An existing account can log in instead.
    registration = request_json(
        "POST",
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name or None,
        },
    )

    if registration is not None:
        print("Registration response:")
        show_response(registration)

    login = request_json(
        "POST",
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )

    if login is None or login.status_code != 200:
        record(
            "Login",
            False,
            f"HTTP {login.status_code}" if login is not None else "No response",
        )
        if login is not None:
            show_response(login)
        return print_summary()

    try:
        login_data = login.json()
    except ValueError:
        record("Login response format", False, "Expected JSON.")
        return print_summary()

    token = login_data.get("access_token")
    if not token:
        record("Access token", False, "No access_token returned.")
        return print_summary()

    session.headers.update({"Authorization": f"Bearer {token}"})
    record("Login", True, "Access token obtained; token not printed.")

    # 3. Verify authenticated identity
    response = request_json("GET", "/api/v1/auth/me")
    record(
        "Authenticated user (/auth/me)",
        response is not None and response.status_code == 200,
        f"HTTP {response.status_code}" if response is not None else "",
    )
    if response is not None:
        show_response(response)

    # 4. Create a test case
    print("\n--- Case APIs ---")
    case_payload = {
        "title": "API Integration Test Case",
        "description": "Created by the local API integration test.",
        "case_type": "civil",
    }

    response = request_json(
        "POST",
        "/api/v1/cases",
        json=case_payload,
    )

    case_id = None
    if response is not None:
        show_response(response)
        if response.status_code in (200, 201):
            try:
                case_data = response.json()
                case_id = case_data.get("id")
            except ValueError:
                pass

    record(
        "Create case",
        case_id is not None,
        f"Case ID: {case_id}" if case_id else "Check response/schema.",
    )

    # 5. List cases
    response = request_json("GET", "/api/v1/cases")
    record(
        "List cases",
        response is not None and response.status_code == 200,
        f"HTTP {response.status_code}" if response is not None else "",
    )
    if response is not None:
        show_response(response)

    # 6. Optional document upload and processing
    print("\n--- Document APIs (optional) ---")
    pdf_input = input(
        "PDF path to upload (press Enter to skip): "
    ).strip().strip('"')

    if not pdf_input:
        print("Document upload skipped.")
    elif not case_id:
        record(
            "Document upload",
            False,
            "Cannot upload because case creation failed.",
        )
    else:
        pdf_path = Path(pdf_input).expanduser()

        if not pdf_path.is_file():
            record("PDF file exists", False, str(pdf_path))
        else:
            with pdf_path.open("rb") as file_obj:
                response = request_json(
                    "POST",
                    f"/api/v1/cases/{case_id}/documents",
                    files={
                        "file": (
                            pdf_path.name,
                            file_obj,
                            "application/pdf",
                        )
                    },
                    timeout=120,
                )

            document_id = None
            if response is not None:
                show_response(response)
                if response.status_code in (200, 201):
                    try:
                        document_id = response.json().get("id")
                    except ValueError:
                        pass

            record(
                "Upload document",
                document_id is not None,
                f"Document ID: {document_id}"
                if document_id else "Check upload response.",
            )

            if document_id:
                response = request_json(
                    "POST",
                    f"/api/v1/cases/{case_id}/documents/"
                    f"{document_id}/process",
                    timeout=300,
                )
                record(
                    "Process document",
                    response is not None
                    and response.status_code == 200,
                    f"HTTP {response.status_code}"
                    if response is not None else "",
                )
                if response is not None:
                    show_response(response)

    # 7. Inspect OpenAPI request schemas for AI endpoints
    print("\n--- AI Endpoint Schema Inspection ---")
    response = request_json("GET", "/openapi.json")

    if response is None or response.status_code != 200:
        record("OpenAPI schema inspection", False)
        return print_summary()

    openapi = response.json()
    paths = openapi.get("paths", {})
    schemas = openapi.get("components", {}).get("schemas", {})

    ai_endpoints = [
        ("/api/v1/classification/predict", "post"),
        ("/api/v1/ner/extract", "post"),
        ("/api/v1/precedents/search", "post"),
        (
            "/api/v1/cases/{case_id}/documents/"
            "{document_id}/important-facts",
            "post",
        ),
        ("/api/v1/cases/{case_id}/chat", "post"),
        ("/api/v1/cases/ai-draft", "post"),
    ]

    for path, method in ai_endpoints:
        operation = paths.get(path, {}).get(method)

        if not operation:
            print(f"\n{method.upper()} {path}: not found")
            continue

        print(f"\n{method.upper()} {path}")
        print("Summary:", operation.get("summary", "Not specified"))

        request_body = operation.get("requestBody", {})
        content = request_body.get("content", {})

        for media_type, media in content.items():
            schema = media.get("schema", {})
            ref = schema.get("$ref")

            if ref:
                schema_name = ref.rsplit("/", 1)[-1]
                print(f"Request schema: {schema_name}")
                print(json.dumps(
                    schemas.get(schema_name, {}),
                    indent=2,
                ))
            else:
                print(f"{media_type}:")
                print(json.dumps(schema, indent=2))

        for parameter in operation.get("parameters", []):
            print(
                "Parameter:",
                parameter.get("name"),
                "| in:",
                parameter.get("in"),
                "| required:",
                parameter.get("required", False),
            )

    record("OpenAPI schema inspection", True)
    print(
        "\nNote: AI inference endpoints were inspected, "
        "not executed."
    )
    print_summary()


def print_summary():
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    for name, passed in results:
        print(f"{'PASS' if passed else 'FAIL'} - {name}")

    passed_count = sum(passed for _, passed in results)
    failed_count = len(results) - passed_count

    print(f"\nPassed: {passed_count}")
    print(f"Failed: {failed_count}")
    print(f"Total:  {len(results)}")


if __name__ == "__main__":
    main()
