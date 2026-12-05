import os

from openai import OpenAI


class OpenAIClient:

	def __init__(
		self,
		model=None,
		temperature=None
	):

		self.client = OpenAI()

		self.model = (
			model or os.getenv("OPENAI_MODEL")
		)

		if not self.model:

			raise ValueError(
				"Specify an experimental model."
			)

		self.temperature = temperature

		self.calls = 0

		self.input_tokens = 0

		self.output_tokens = 0

	def complete(self, prompt):

		parameters = {
			"model": self.model,
			"messages": [
				{
					"role": "user",
					"content": prompt
				}
			]
		}

		if self.temperature is not None:

			parameters["temperature"] = self.temperature

		response = (
			self.client.chat.completions.create(
				**parameters
			)
		)

		self.calls += 1

		if response.usage is not None:

			self.input_tokens += (
				response.usage.prompt_tokens
			)

			self.output_tokens += (
				response.usage.completion_tokens
			)

		return (
			response.choices[0].message.content
			or ""
		)

	def usage(self):

		return {
			"llm_calls": self.calls,
			"input_tokens": self.input_tokens,
			"output_tokens": self.output_tokens,
			"total_tokens": (
				self.input_tokens
				+ self.output_tokens
			)
		}