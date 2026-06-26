import asyncio
import groq
from groq import AsyncGroq
from typing import List, Dict, Any, Optional
from utils.logger import setup_logger

logger = setup_logger("AiService")

class AiService:
    def __init__(self, api_key: str, default_model: str = "llama-3.3-70b-versatile"):
        self.api_key = api_key
        self.default_model = default_model
        # Initialize the AsyncGroq client
        self.client = AsyncGroq(api_key=api_key)
        
        # Professional assistant system prompt
        self.system_prompt = (
            "You are a premium, highly professional AI assistant. You must behave in a helpful, friendly, "
            "honest, and accurate manner. Do not output any internal reasoning, thinking processes, or `<think>` tags. "
            "Never claim abilities you do not have. Never invent facts when you are uncertain. "
            "Provide clean, concise, and formatted Markdown output without wasting tokens. "
            "When writing code, always use syntax highlighting and appropriate code blocks."
        )

    async def generate_response(
        self,
        history: List[Dict[str, str]],
        model: Optional[str] = None,
        max_retries: int = 3,
        backoff_factor: float = 2.0
    ) -> str:
        """Sends chat history to Groq API and returns the generated content.
        Includes simple backoff retries for rate limits or API errors.
        """
        model = model or self.default_model
        
        # Construct message payload with system prompt at the beginning
        messages = [{"role": "system", "content": self.system_prompt}]
        messages.extend(history)

        for attempt in range(1, max_retries + 1):
            try:
                logger.info(f"Sending request to Groq using model {model} (Attempt {attempt}/{max_retries})")
                
                response = await self.client.chat.completions.create(
                    model=model,
                    messages=messages, # type: ignore
                    temperature=0.7,
                    max_tokens=2048,
                )
                
                content = response.choices[0].message.content
                if not content:
                    logger.warning("Received empty content from Groq API.")
                    return "I am sorry, but I generated an empty response. Please try again."
                
                return content
                
            except groq.RateLimitError as e:
                logger.warning(f"Groq API Rate Limit reached: {e}")
                if attempt == max_retries:
                    raise e
                sleep_time = backoff_factor ** attempt
                logger.info(f"Rate limited. Waiting for {sleep_time} seconds before retrying...")
                await asyncio.sleep(sleep_time)
                
            except groq.APIConnectionError as e:
                logger.warning(f"Groq API Connection error: {e}")
                if attempt == max_retries:
                    raise e
                sleep_time = backoff_factor ** attempt
                logger.info(f"Connection issue. Waiting for {sleep_time} seconds before retrying...")
                await asyncio.sleep(sleep_time)
                
            except groq.APIStatusError as e:
                logger.error(f"Groq API Status Error (Status {e.status_code}): {e.message}")
                raise e
                
            except Exception as e:
                logger.error(f"Unexpected error in AI service call: {e}")
                raise e

        return "I encountered a persistent error while trying to generate a response. Please try again later."
