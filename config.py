import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from lang_models import LangModel

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")
gemini_api_key = os.getenv("GEMINI_API_KEY")
groq_api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("OPENROUTER_API_KEY was not found in the .env file.")

if not gemini_api_key:
    raise ValueError("GEMINI_API_KEY was not found in the .env file.")

if not groq_api_key:
    raise ValueError("GROQ_API_KEY was not found in the .env file.")

# LangChain chat models
openrouter_llm = ChatOpenAI(
    model="openrouter/free",
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key,
)

groq_llm = ChatOpenAI(
    model="openai/gpt-oss-20b",
    base_url="https://api.groq.com/openai/v1",
    api_key=groq_api_key,
    max_tokens=4000,
)

gemini_narrator_llm = ChatGoogleGenerativeAI(
    model="gemini-3.8-flash",
    google_api_key=gemini_api_key,
    max_output_tokens=6000,
)

gemini_flash_llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    google_api_key=gemini_api_key,
)

# Shared LangModel wrappers with retries and structured output support
lang_openrouter_model = LangModel(openrouter_llm, wait_times=[15, 30, 60])
lang_groq_model = LangModel(groq_llm, wait_times=[5, 15, 30])
lang_gemini_narrator_model = LangModel(gemini_narrator_llm, wait_times=[5, 15, 30])
lang_gemini_flash_model = LangModel(gemini_flash_llm, wait_times=[5, 15, 30])

# Backwards-compatible aliases
langchain_client = openrouter_llm
lang_model = lang_groq_model
