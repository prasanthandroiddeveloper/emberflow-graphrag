"""Settings for the copilot: Neo4j connection and Groq LLM, read from .env."""
import os

from dotenv import load_dotenv

load_dotenv()  # in Docker the values already come from env_file; locally from .env


def neo4j_settings():
    # Aura's downloaded credentials file uses NEO4J_USERNAME; NEO4J_USER also works.
    return (
        os.environ["NEO4J_URI"],
        os.environ.get("NEO4J_USERNAME") or os.environ.get("NEO4J_USER", "neo4j"),
        os.environ["NEO4J_PASSWORD"],
    )


def neo4j_database():
    return os.environ.get("NEO4J_DATABASE") or None


def groq_key():
    """The Groq API key, or None if it is missing or still the placeholder."""
    key = os.environ.get("GROQ_API_KEY", "").strip()
    return key if key and not key.startswith("your_") else None


def groq_model():
    return os.environ.get("GROQ_MODEL") or "openai/gpt-oss-120b"
