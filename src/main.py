import os
import sys

from dotenv import load_dotenv  # type: ignore

from src.agent.loop import run_agent
from src.utils.logger import setup_logging


def main():
    """CLI entry point for the banking assistant agent."""
    load_dotenv()
    setup_logging()

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY environment variable not set")
        sys.exit(1)

    if len(sys.argv) < 2:
        print("Usage: python src/main.py <user message>")
        print("Example: python src/main.py 'What is the balance of account ACC-001?'")
        sys.exit(1)

    user_message = " ".join(sys.argv[1:])

    print(f"\n{'='*70}")
    print(f"User: {user_message}")
    print(f"{'='*70}\n")

    response = run_agent(user_message, api_key=api_key)

    print(f"Agent: {response}\n")


if __name__ == "__main__":
    main()
