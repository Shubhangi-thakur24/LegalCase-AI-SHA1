import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

env_path = Path(__file__).resolve().parent / "backend" / ".env"
load_dotenv(dotenv_path=env_path)
load_dotenv()

api_key = os.getenv("CLAUDE_API_KEY")
if not api_key:
    raise ValueError("CLAUDE_API_KEY is not set. Please configure it in backend/.env or as an environment variable.")

base_url = os.getenv("CLAUDE_BASE_URL", "https://api.ai.kodekloud.com/v1")

client = OpenAI(
    api_key=api_key,
    base_url=base_url,
)

response = client.chat.completions.create(
    model=os.getenv("CLAUDE_MODEL", "claude-haiku-5"),
    messages=[{"role": "user", "content": "In a single sentence, why should someone choose KodeKloud over other platforms to learn DevOps?"}]
)
print(response.choices[0].message.content)