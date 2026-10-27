# smoke_agent.py
import asyncio
import logging
import os
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
# Silence noisy HTTP chatter — keep model errors visible
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("googleapiclient.discovery_cache").setLevel(logging.ERROR)

from run import run_agent


async def main():
    print("\n=== Running agent ===\n")
    print(f"Model: {os.getenv('OPENAI_MODEL', 'gpt-4o-mini')}")
    print(f"Key present: {'yes' if os.getenv('OPENAI_API_KEY') else 'NO — check .env'}\n")

    answer = await run_agent(
        user_input=(
            "Find the current cricket India vs New Zealand, T20I standings and email them to "
            "priazbusiness1990@gmail.com"
        ),
        default_recipient="priazbusiness1990@gmail.com",
        thread_id="smoke-test",
        max_steps=8,
    )
    print("\n=== FINAL ANSWER ===\n")
    print(answer)


if __name__ == "__main__":
    asyncio.run(main())