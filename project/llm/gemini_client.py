
import os

from google import genai
from google.genai import types


class GeminiClient:

    def __init__(self, model=None, temperature=None):

        api_key = os.getenv("GEMINI_API_KEY")
            raise ValueError(
                "GEMINI_API_KEY is not configured."
            )

        self.client = genai.Client(api_key=api_key)

        self.model = model or os.getenv("GEMINI_MODEL")

        if not self.model:
            raise ValueError(
                "GEMINI_MODEL is not configured."
            )

        self.temperature = temperature

        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.total_tokens = 0

    def complete(self, prompt):

        parameters = {
            "model": self.model,
            "contents": prompt
        }

        if self.temperature is not None:

            parameters["config"] = (
                types.GenerateContentConfig(
                    temperature=self.temperature
                )
            )

        self.calls += 1

        response = self.client.models.generate_content(
            **parameters
        )

        usage = response.usage_metadata

        if usage is not None:

            self.input_tokens += (
                usage.prompt_token_count or 0
            )

            self.output_tokens += (
                usage.candidates_token_count or 0
            )

            self.total_tokens += (
                usage.total_token_count or 0
            )

        if not response.text:

            raise RuntimeError(
                "Gemini returned an empty response."
            )

        return response.text

    def usage(self):

        return {
            "llm_provider": "gemini",
            "llm_model": self.model,
            "llm_calls": self.calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens
        }
