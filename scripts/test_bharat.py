import asyncio
from backend.rag.llm.bharat_gguf_provider import BharatGGUFProvider


async def main():
    p = BharatGGUFProvider()
    msg = [{"role": "user", "content": "Return JSON: {\"ok\": true}"}]
    try:
        r = await p.generate_with_messages(msg, max_tokens=40)
        print(r)
    except Exception as e:
        print(e)


asyncio.run(main())
