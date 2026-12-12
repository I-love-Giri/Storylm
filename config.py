import os
from dotenv import load_dotenv
from openai import OpenAI
from google import genai
from langchain_openai import ChatOpenAI

from lang_models import LangModel

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")
gemini_api_key = os.getenv("GEMINI_API_KEY")
groq_api_key = os.getenv("GROQ_API_KEY")


langchain_client = ChatOpenAI(
    model="openrouter/free",
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key,
)

lang_openrouter_model = LangModel(langchain_client)


if not api_key:
    raise ValueError("OPENROUTER_API_KEY was not found in the .env file.")

if not gemini_api_key:
    raise ValueError("GEMINI_API_KEY was not found in the .env file.")

if not groq_api_key:
    raise ValueError("GROQ_API_KEY was not found in the .env file.")

client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
gemini_client = genai.Client(api_key=gemini_api_key)
groq_client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=groq_api_key)
