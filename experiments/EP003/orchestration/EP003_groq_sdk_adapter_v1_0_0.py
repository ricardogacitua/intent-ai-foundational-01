
from groq import Groq, APIStatusError
from urllib.error import HTTPError, URLError
from io import BytesIO

def invoke_provider(payload, api_key, timeout):

	try:
		with Groq(
			api_key=api_key,
			base_url="https://api.groq.com/openai/v1",
			timeout=timeout,
			max_retries=0
		) as client:

			response = (
				client.chat.completions
				.with_raw_response.create(**payload)
			)

			http = response.http_response

			headers = {
				key: value
				for key, value in http.headers.items()
				if key.lower() in {
					"x-request-id",
					"date",
					"retry-after",
					"x-ratelimit-remaining-requests",
					"x-ratelimit-remaining-tokens"
				}
			}

			return http.content, http.status_code, headers

	except APIStatusError as exc:

		raise HTTPError(
			url=str(exc.request.url),
			code=exc.status_code,
			msg="Groq API status error",
			hdrs=exc.response.headers,
			fp=BytesIO(exc.response.content)
		) from None

	except Exception as exc:
		from groq import APIConnectionError

		if isinstance(exc, APIConnectionError):
			raise URLError(type(exc).__name__) from None

		raise
