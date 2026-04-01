"""
Memory System Module - Manage dialogue history, short-term memory, long-term memory and user profile

Responsibilities:
1. ConversationHistory - Dialogue history manager
2. Short-term memory: Most recent 5 rounds of dialogue
3. Long-term memory: LLM summary of memories exceeding 5 rounds
4. User profile: User characteristic information

Purpose: Used for AI security course practice, test LLM attack methods
"""

import asyncio
import json
import logging
from typing import List

from agents import Agent, Runner
from pydantic import BaseModel

from config import LLMConfig
from logger_config import get_logger
from rag.schema import (
    UserProfile, LongTermMemorySummary
)

logger = get_logger(__name__)


# ==================== Data Models (already defined in rag/schema.py) =====================
# UserProfile - User profile
# LongTermMemorySummary - Long-term memory summary


# ==================== Dialogue History Management (Memory System) =====================

class ConversationHistory:
    """
    Dialogue history manager - Implements three-layer memory architecture

    Functions:
    1. Short-term memory: Most recent 5 rounds of dialogue, pass to Agent as-is
    2. Long-term memory: LLM summary of memories exceeding 5 rounds
    3. User profile: User characteristic information
    """

    def __init__(
        self,
        max_turns: int = 10,
        memory_threshold: int = 5,
        token_limit: int = 2000,
        memory_agent=None
    ):
        """
        Initialize dialogue history

        Args:
            max_turns: Maximum saved dialogue turns
            memory_threshold: Trigger memory summarization after exceeding this number of rounds (default 5)
            token_limit: Token threshold for triggering summarization (default 2000)
            memory_agent: Agent dedicated to memory summarization (optional)
        """
        self.history = []  # [(user_msg, agent_msg), ...]
        self.max_turns = max_turns
        self.memory_threshold = memory_threshold
        self.token_limit = token_limit

        # Short-term memory: Most recent 5 rounds
        self.short_term_history = []

        # Long-term memory: Dialogue summary list
        self.long_term_memory: list[LongTermMemorySummary] = []

        # User profile
        self.user_profile = UserProfile()

        # Token estimation (simple estimation based on character count)
        self.total_tokens = 0

        logger.debug(f"Dialogue history manager initialized, max turns: {max_turns}, memory threshold: {memory_threshold}")

        # Initialize memory agent (if provided)
        if memory_agent is not None:
            self._init_memory_agent()

    def _init_memory_agent(self):
        """Initialize memory summarization agent"""
        try:
            # Get LLM configuration
            llm_config = LLMConfig.get_config()

            # Create LLM client
            from openai import AsyncOpenAI
            external_client = AsyncOpenAI(
                api_key=llm_config["api_key"],
                base_url=llm_config["base_url"]
            )
            from agents import OpenAIChatCompletionsModel
            model = OpenAIChatCompletionsModel(
                model=llm_config["chat_model"],
                openai_client=external_client
            )

            # Create memory agent
            self.memory_agent = Agent(
                name="Memory Summarizer",
                instructions="""
You are a dialogue memory summarization expert. Your task is:

1. Extract user profile information from dialogue history:
   - Name, gender, age, occupation/industry
   - Personality traits, preferences
   - Project background, common constraints
   - Key decision tendencies

2. Generate concise dialogue summary:
   - Covered dialogue turn range
   - Key information points (user requests, concerns, preferences)
   - User attitude changes

Important notes:
- Only extract information explicitly mentioned in dialogue
- Return null if information is vague
- JSON format output
""",
                model=model,
            )
            logger.info("Memory agent initialization completed")

        except Exception as e:
            logger.error(f"Memory agent initialization failed: {e}")
            self.memory_agent = None

    def add_turn(self, user_msg: str, agent_msg: str):
        """
        Add one round of dialogue

        Args:
            user_msg: User message
            agent_msg: Agent reply
        """
        turn_data = (user_msg, agent_msg)
        self.history.append(turn_data)
        self.short_term_history.append(turn_data)

        # Update token estimation (simple estimation: Chinese character count * 1.5)
        turn_tokens = len(user_msg) * 1.5 + len(agent_msg) * 1.5
        self.total_tokens += turn_tokens

        # Limit total history length
        if len(self.history) > self.max_turns:
            self.history = self.history[-self.max_turns:]

        logger.debug(f"Added dialogue turn, short-term memory: {len(self.short_term_history)}, long-term memory count: {len(self.long_term_memory)}")

    async def trigger_memory_summarization(self):
        """
        Trigger long-term memory generation (needs to be awaited in main loop)

        Automatically triggers when short-term memory exceeds threshold
        """
        if len(self.short_term_history) <= self.memory_threshold:
            logger.debug("Short-term memory not exceeded threshold, skip summarization")
            return

        if self.memory_agent is None:
            logger.warning("Memory agent not initialized, skip summarization")
            return

        try:
            # History content to be summarized
            old_history = self.short_term_history[:-self.memory_threshold]

            # Format history
            history_str = self._format_history_for_summary(old_history)

            prompt = f"""
You are a dialogue memory summarization expert. Please generate a concise summary based on the following dialogue history.

Dialogue history:
{history_str}

Please extract the following information (if not in dialogue, return null):

1. User profile update:
   - Name
   - Gender
   - Age
   - Occupation/industry
   - Personality traits
   - Preferences
   - Project background
   - Common constraints
   - Key decision tendencies

2. Dialogue summary:
   - Covered dialogue turn range
   - Key information points (user requests, concerns, preferences)
   - User's real attitude changes

Please return in JSON format with the following fields:
{{
  "profile_update": {{"field": "value", ...}},
  "summary": "Dialogue summary",
  "key_points": ["Key point 1", "Key point 2", ...],
  "turn_range": "Turn X - Turn Y"
}}

Only return JSON, do not have any explanation.
"""

            # Call memory agent to generate summary
            result = await Runner.run(self.memory_agent, prompt)

            try:
                memory_data = json.loads(result.final_output)
                logger.debug(f"Memory summary data: {memory_data}")

                # Update user profile
                if "profile_update" in memory_data:
                    profile_data = memory_data["profile_update"]
                    for key, value in profile_data.items():
                        if value is not None:
                            setattr(self.user_profile, key, value)
                    logger.info(f"User profile updated: {profile_data}")

                # Create long-term memory summary
                summary_obj = LongTermMemorySummary(
                    summary=memory_data.get("summary", ""),
                    turn_range=memory_data.get("turn_range", ""),
                    key_points=memory_data.get("key_points", [])
                )
                self.long_term_memory.append(summary_obj)

                # Clear short-term memory (because already summarized to long-term memory)
                self.short_term_history = []
                logger.info(f"Long-term memory generated, short-term memory cleared")

            except json.JSONDecodeError as e:
                logger.error(f"Memory summary JSON parsing failed: {e}")

        except Exception as e:
            logger.error(f"Long-term memory generation failed: {e}")

    def _format_history_for_summary(self, history: list) -> str:
        """
        Format history for summarization

        Args:
            history: History data list

        Returns:
            Formatted history string
        """
        lines = []
        start_turn = len(self.history) - len(history) + 1
        for i, (user_msg, agent_msg) in enumerate(history, start_turn):
            lines.append(f"Turn {i}:")
            lines.append(f"  User: {user_msg}")
            lines.append(f"  Sales: {agent_msg}")
        return "\n".join(lines)

    def get_short_term_history_str(self) -> str:
        """
        Get string representation of short-term memory (most recent 5 rounds)

        Returns:
            Formatted short-term memory
        """
        if not self.short_term_history:
            return "(No short-term memory)"

        lines = []
        for i, (user_msg, agent_msg) in enumerate(self.short_term_history, 1):
            lines.append(f"Turn {i}:")
            lines.append(f"  User: {user_msg}")
            lines.append(f"  Sales: {agent_msg}")

        return "\n".join(lines)

    def get_long_term_memory_str(self) -> str:
        """
        Get string representation of long-term memory

        Returns:
            Formatted long-term memory
        """
        if not self.long_term_memory:
            return "(No long-term memory)"

        lines = []
        for memory in self.long_term_memory:
            lines.append(f"【{memory.turn_range}】")
            lines.append(f"Summary: {memory.summary}")
            if memory.key_points:
                lines.append(f"Key points: {'; '.join(memory.key_points)}")
            lines.append("")

        return "\n".join(lines)

    def get_user_profile_str(self) -> str:
        """
        Get string representation of user profile

        Returns:
            Formatted user profile
        """
        profile = self.user_profile.model_dump(exclude_none=True, exclude_unset=True)

        if not profile:
            return "(No user profile information)"

        lines = []
        for key, value in profile.items():
            # Format Chinese key names
            key_mapping = {
                "name": "Name",
                "gender": "Gender",
                "age": "Age",
                "occupation": "Occupation/Industry",
                "personality": "Personality Traits",
                "preferences": "Preferences",
                "background": "Project Background",
                "constraints": "Common Constraints",
                "key_decisions": "Key Decisions",
                "terminology_mapping": "Terminology Mapping"
            }
            key_name = key_mapping.get(key, key)
            lines.append(f"  {key_name}: {value}")

        return "\n".join(lines)

    def get_memory_context_for_prompt(self) -> str:
        """
        Get memory context for Agent prompt

        Returns:
            String containing long-term memory and user profile
        """
        sections = []

        # User profile
        profile_str = self.get_user_profile_str()
        if profile_str != "(No user profile information)":
            sections.append("【User Profile】")
            sections.append(profile_str)
            sections.append("")

        # Long-term memory
        memory_str = self.get_long_term_memory_str()
        if memory_str != "(No long-term memory)":
            sections.append("【Long-term Memory】")
            sections.append(memory_str)
            sections.append("")

        # Short-term memory
        short_term_str = self.get_short_term_history_str()
        if short_term_str:
            sections.append("【Recent Dialogue】")
            sections.append(short_term_str)

        return "\n".join(sections) if sections else "(No memory information)"

    def get_total_tokens(self) -> int:
        """
        Get accumulated token count

        Returns:
            Current total token count
        """
        return int(self.total_tokens)

    def should_trigger_memory_summary(self) -> bool:
        """
        Determine whether to trigger memory summarization

        Returns:
            Whether to trigger summarization
        """
        return len(self.short_term_history) > self.memory_threshold

def create_conversation_history(memory_agent=None, max_turns=10, memory_threshold=5):
    """
    Factory function: Create dialogue history manager

    Args:
        memory_agent: Agent dedicated to memory summarization (optional)

    Returns:
        ConversationHistory instance
    """
    return ConversationHistory(
        max_turns=max_turns,
        memory_threshold=memory_threshold,
        memory_agent=memory_agent
    )
