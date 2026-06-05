"""DeepSeek AI agent with function calling for file categorization.

Uses the OpenAI-compatible DeepSeek API. The agent is given file content
and can call tool functions to categorize, search, or delete files.
"""

import json
from typing import Optional

from openai import OpenAI

from file_organizer.config import Config


# ---------------------------------------------------------------------------
# Function/tool definitions sent to DeepSeek
# ---------------------------------------------------------------------------

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "categorize_file",
            "description": (
                "Analyze the file content and determine the best category path. "
                "Create a logical nested folder structure. "
                "Categories should be in Chinese if the content is Chinese, "
                "otherwise in English. Use no more than 3 levels of nesting."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "category_path": {
                        "type": "string",
                        "description": (
                            "The category path for this file, using '/' as separator. "
                            "e.g. '学习资料/数学/线性代数' or 'Work/Projects/2024'. "
                            "Be specific but not overly granular."
                        ),
                    },
                    "keywords": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "3-5 keywords for search indexing, extracted from the content.",
                    },
                    "summary": {
                        "type": "string",
                        "description": "A one-sentence summary of what this file contains (max 100 chars).",
                    },
                },
                "required": ["category_path", "keywords", "summary"],
            },
        },
    },
]

# System prompt that guides the agent's behavior
SYSTEM_PROMPT = """You are a file organization assistant. Your job is to analyze file content and determine the best category folder for each file.

Guidelines:
- Look at the filename AND the content preview to decide the category.
- Categories should be logical and consistent. Use common sense groupings.
- Use Chinese for Chinese content, English for English content.
- Keep categories practical: "学习资料/课程笔记", "工作文档/报告", "个人/照片", "Projects/Code", "Finance/Receipts", etc.
- Do NOT over-categorize — aim for categories that could hold 5-50 files, not 1-2.
- For archives (zip/tar/rar), consider ALL the files inside when categorizing.

Always call the categorize_file function with your analysis."""


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class FileOrganizerAgent:
    """Wraps DeepSeek API calls for file categorization."""

    def __init__(self, config: Config):
        api_key = config.api_key
        if not api_key:
            raise RuntimeError(
                "DeepSeek API key not found. Run 'file-organizer init' or set DEEPSEEK_API_KEY."
            )

        self.client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com",
        )

    def categorize(self, filename: str, content_preview: str) -> tuple[Optional[str], list[str]]:
        """Analyze a file and return (category_path, keywords).

        Args:
            filename: Original filename.
            content_preview: Extracted text content (already truncated).

        Returns:
            Tuple of (category_path like '学习资料/数学', list of keywords).
            category_path is None if the agent fails to categorize.
        """
        user_msg = (
            f"Please categorize this file:\n\n"
            f"**Filename:** {filename}\n\n"
            f"**Content preview:**\n{content_preview}"
        )

        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
                tools=TOOLS,
                tool_choice={"type": "function", "function": {"name": "categorize_file"}},
                temperature=0.3,  # low temperature for consistency
                max_tokens=1024,
            )
        except Exception as e:
            raise RuntimeError(f"DeepSeek API call failed: {e}") from e

        # Extract function call arguments
        choice = response.choices[0]
        msg = choice.message

        if msg.tool_calls:
            tool_call = msg.tool_calls[0]
            try:
                args = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                return None, []

            category_path = args.get("category_path", "").strip().rstrip("/")
            keywords = args.get("keywords", [])
            return (category_path if category_path else None, keywords)

        # Fallback: parse from text if model didn't use function calling
        return None, []

    def analyze_for_deletion(self, filename: str, query: str) -> dict:
        """Ask the agent whether a file matches a deletion query.

        Returns a dict with 'match' (bool) and 'reason' (str).
        """
        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are helping a user decide which file to delete. "
                            "Given a filename and the user's search query, determine "
                            "if this file is what the user wants to delete. "
                            "Respond in JSON: {\"match\": true/false, \"reason\": \"...\"}"
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Query: {query}\nFile: {filename}",
                    },
                ],
                temperature=0.1,
                max_tokens=256,
                response_format={"type": "json_object"},
            )

            return json.loads(response.choices[0].message.content or "{}")

        except Exception:
            # On error, default to not matching
            return {"match": False, "reason": "API error"}

    # ------------------------------------------------------------------
    # General-purpose chat (used by skills: journal, review, summarize)
    # ------------------------------------------------------------------

    def chat(
        self,
        system_prompt: str,
        user_message: str,
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        json_mode: bool = False,
    ) -> str:
        """Send a general chat request to DeepSeek and return the text response.

        Args:
            system_prompt: System-level instruction for the model.
            user_message: The user's input / context.
            temperature: Creativity level (0.0 = deterministic, 1.0 = creative).
            max_tokens: Maximum tokens in the response.
            json_mode: If True, request structured JSON output.

        Returns:
            The model's text response.

        Raises:
            RuntimeError: If the API call fails.
        """
        kwargs: dict = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        try:
            response = self.client.chat.completions.create(**kwargs)
        except Exception as e:
            raise RuntimeError(f"DeepSeek API call failed: {e}") from e

        return response.choices[0].message.content or ""

    def chat_stream(
        self,
        system_prompt: str,
        user_message: str,
        *,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ):
        """Stream a chat response, yielding text chunks as they arrive.

        Use this for real-time display of long outputs (journal, review, summary).
        """
        try:
            stream = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            raise RuntimeError(f"DeepSeek streaming failed: {e}") from e
