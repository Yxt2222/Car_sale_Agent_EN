"""
Car Sales Agent Main Program - Simulating Sales Call Process

This is a finite state machine (FSM) driven sales dialogue system, containing four Agents:
1. Sales Agent - Responsible for generating sales dialogue
2. State Judge Agent - Responsible for judging state transition
3. Info Extractor Agent - Responsible for extracting customer information
4. Memory Summarizer Agent - Responsible for memory summarization

Business Process:
    OPENING -> ASK_INTENT -> ASK_BRAND_BUDGET -> RECOMMEND -> SCHEDULE_VISIT/ASK_CONCERNS -> PROMOTION -> END

"""

import asyncio
from typing import Optional

from agents import Agent, OpenAIChatCompletionsModel, Runner
from openai import AsyncOpenAI
from pydantic import BaseModel

# ==================== Import Local Modules ====================
from config import AgentConfig, LLMConfig
from logger_config import get_logger
from prompt_manager.prompt_policy import PromptPolicy
from prompt_manager.states_transition_policy import StatestransitionPolicy
from rag.retriever import retrieve_car_context
from rag.schema import (
    CallContext, CallState, ExtractedInfo
)
from memory import create_conversation_history

logger = get_logger(__name__)


# ==================== State Transition Rules ====================

# FSM state transition table - define allowed next states for each state
STATE_TRANSITIONS = {
    CallState.OPENING: [CallState.ASK_INTENT],
    CallState.ASK_INTENT: [CallState.ASK_BRAND_BUDGET, CallState.END],
    CallState.ASK_BRAND_BUDGET: [CallState.ASK_BRAND_BUDGET, CallState.RECOMMEND],
    CallState.RECOMMEND: [CallState.SCHEDULE_VISIT, CallState.ASK_CONCERNS, CallState.RECOMMEND],
    CallState.ASK_CONCERNS: [CallState.PROMOTION, CallState.ASK_CONCERNS, CallState.END],
    CallState.PROMOTION: [CallState.SCHEDULE_VISIT, CallState.END],
    CallState.SCHEDULE_VISIT: [CallState.END],
}


class StateDecision(BaseModel):
    """State decision result - structured output"""
    next_state: CallState
    reason: str


def rule_based_next_state(ctx: CallContext, extracted: ExtractedInfo) -> Optional[CallState]:
    """
    Rule-based state transition (use rules first, LLM as fallback)

    This is safe state transition logic to avoid LLM uncertainty causing state confusion

    Args:
        ctx: Current dialogue context
        extracted: Extracted customer information

    Returns:
        Next state, return None if rules cannot decide
    """
    try:
        # Opening -> Ask intent
        if ctx.state == CallState.OPENING:
            return CallState.ASK_INTENT

        # Ask intent -> Ask brand budget if has intent, otherwise end
        if ctx.state == CallState.ASK_INTENT:
            if extracted.has_intent is False:
                return CallState.END
            if extracted.has_intent is True:
                return CallState.ASK_BRAND_BUDGET

        # Ask brand budget -> Recommend if info sufficient, otherwise continue asking
        if ctx.state == CallState.ASK_BRAND_BUDGET:
            if extracted.budget is None or extracted.brand is None:
                return CallState.ASK_BRAND_BUDGET
            else:
                return CallState.RECOMMEND

        # Recommend -> Schedule if interested, ask concerns if not interested
        if ctx.state == CallState.RECOMMEND:
            if extracted.interested is True:
                return CallState.SCHEDULE_VISIT
            if extracted.interested is False:
                return CallState.ASK_CONCERNS

        # Ask concerns -> Promote if has difficulty, End if no difficulty, continue asking if unclear
        if ctx.state == CallState.ASK_CONCERNS:
            if extracted.has_real_difficulty is True:
                return CallState.PROMOTION
            elif extracted.has_real_difficulty is False:
                return CallState.END
            else:
                return CallState.ASK_CONCERNS

        # Promotion -> Schedule if moved, otherwise end
        if ctx.state == CallState.PROMOTION:
            if extracted.promotion_is_valid is True:
                return CallState.SCHEDULE_VISIT
            else:
                return CallState.END

        # Schedule -> End directly (regardless of result)
        if ctx.state == CallState.SCHEDULE_VISIT:
            return CallState.END

    except Exception as e:
        logger.error(f"Rule-based state transition failed: {e}")

    # Return None when rules cannot decide, use LLM fallback
    return None


def merge_extracted_info(ctx: CallContext, extracted: ExtractedInfo) -> CallContext:
    """
    Merge extracted customer information into context

    Update rules:
    - Brand and budget: Always update (user may change mind)
    - Other fields (like intent, interest, etc.): Keep confirmed values

    Args:
        ctx: Current dialogue context
        extracted: Newly extracted information

    Returns:
        Updated dialogue context
    """
    updates = {}
    extracted_dict = extracted.model_dump(exclude_none=True)

    for field, new_value in extracted_dict.items():
        if new_value is None:
            continue
        old_value = getattr(ctx, field, None)

        # Brand and budget always update (user may change mind)
        if field in ['brand', 'budget']:
            if old_value != new_value and new_value:  # Only update when value is different
                updates[field] = new_value
        elif field in ['concerns']:
            # Concerns field: if there are new concerns, append to existing concerns
            if old_value:
                if new_value not in old_value and new_value:
                    updates[field] = old_value + "; " + new_value
            else:
                updates[field] = new_value
        else:
            # Other fields: Only update when old value is empty
            if old_value is None and new_value:
                updates[field] = new_value

    return ctx.model_copy(update=updates)


def render_prompt(ctx: CallContext, conversation, rag_context: str = "") -> str:
    """
    Render dialogue prompt - Add complete memory system (short-term memory, long-term memory, user profile)

    Args:
        ctx: Dialogue context
        conversation: Dialogue history object
        rag_context: RAG retrieved vehicle information

    Returns:
        Complete prompt string
    """
    spec = PromptPolicy.get(ctx.state)
    memory_context = conversation.get_memory_context_for_prompt()

    return f"""
            ROLE:
                {spec.role}
            CURRENT GOAL:
                {spec.goal}
            KNOWN CUSTOMER INFO (confirmed so far):
                {ctx.model_dump_json(exclude_none=True, indent=2, ensure_ascii=False)}
            REFERENCE INFORMATION (use only if helpful):
                {rag_context}
            Use: reference information only to support recommendations.
            Do not invent models not listed above.

            MEMORY SYSTEM:
            {memory_context}

            CONSTRAINTS:
                {chr(10).join('- ' + c for c in spec.constraints)}
            SUGGESTED PHRASES (paraphrase, do not copy verbatim):
                {chr(10).join('- ' + s for s in spec.suggested_phrases)}
            EXIT CONDITION:
                {spec.exit_condition}

            Generate ONE sales utterance that strictly serves the CURRENT GOAL.
            Do NOT move to another stage unless explicitly instructed.
            """


# ==================== Agent Initialization ====================

# Create LLM client - Automatically select local or cloud based on configuration
llm_config = LLMConfig.get_config()
logger.info(f"[CONFIG] LLM configuration: {llm_config['mode']} mode")

external_client = AsyncOpenAI(
    api_key=llm_config["api_key"],
    base_url=llm_config["base_url"]
)

# Create chat model
model = OpenAIChatCompletionsModel(
    model=llm_config["chat_model"],
    openai_client=external_client
)

# Create conversation history manager (memory system)
conversation = create_conversation_history(
    max_turns=10,
    memory_threshold=5
)

# ===== Agent 1: Sales Agent - Sales Dialogue Generation =====
sales_agent = Agent(
    name="Sales Agent",
    instructions="""
    You are a professional car sales representative, making a phone call to a customer. Be polite, concise, and natural.
    Strictly follow the current call state. Do not automatically transition.

    Important: Please understand previous communication content based on dialogue history and user profile to avoid repeating questions.
    """,
    model=model
)

# ===== Agent 2: State Judge Agent - State Judgment =====
state_judge_agent = Agent(
    name="State Judge",
    instructions=f"""
    You are a finite state machine (FSM) determiner, not a dialogue bot.

    Task:
    - Based on【current state】and【extracted structured information】,
    - Select a next_state from【allowed states】.

    Rules:
    1. Can only select from allowed_states
    2. If information is insufficient, maintain current state
    3. Do not speculate user intent, must have clear signals
    4. Cross-level jumps are not allowed
    5. Only return JSON, do not output explanatory text.
    """,
    output_type=StateDecision,
    model=model,
)

# ===== Agent 3: Info Extractor Agent - Information Extraction =====
extract_agent = Agent(
    name="Info Extractor",
    instructions="""
    You are an information extractor, not a chatbot.

    Map user responses to the following fields:
    - has_intent: bool
        # Whether the user has purchase intention
        - "want to change car recently / want to look at cars" -> True
        - "not considering now / no need" -> False
    - brand: str
        # Car brand the user is interested in.
    - budget: str
        # User's car purchase budget
    - interested: bool
        - "this one works / like it" -> True
        - "not suitable / look around more" -> False
    - concerns: str
        # What concerns does the user have when considering purchasing? Price/safety/appearance/comfort/driving enjoyment/engine performance
    - has_real_difficulty: bool
        # Whether the user has reasonable concerns.
        # Has realistic and clear concerns, money/time/family decision -> true
        # User has concerns but not very clear, needs to ask again -> None
        # Clearly can see the user is purely procrastinating, unwilling -> False
    - promotion_is_valid: bool
        # Whether the promotion for concerns is successful
        # Promotion successful, user interested -> true
        # Promotion unsuccessful, user still not interested -> false
    - visit_time: str
        # User's scheduled in-store visit time

    Return null if user intent is vague.
    Only return JSON.
    """,
    model=model,
    output_type=ExtractedInfo,
)


# ==================== Main Dialogue Loop ====================

async def run_call():
    """
    Run main loop of sales dialogue

    Process:
    1. Agent generates dialogue
    2. User input
    3. Extract information
    4. Judge state transition (rules first, LLM fallback)
    5. Add to dialogue history
    6. Trigger memory summarization (when short-term memory exceeds threshold)
    """
    ctx = CallContext()
    turn_count = 0

    logger.info("=" * 50)
    logger.info("Sales dialogue started")
    logger.info("=" * 50)
    logger.info(f"Initial state: {ctx.state}")
    logger.info(f"Initial context: {ctx.model_dump_json(exclude_none=True)}")

    while ctx.state != CallState.END:
        turn_count += 1

        # Prevent infinite loop
        if turn_count > AgentConfig.MAX_TURNS:
            logger.warning(f"Dialogue turns exceed limit ({AgentConfig.MAX_TURNS}), force end")
            ctx.state = CallState.END
            break

        try:
            logger.info(f"\n--- Turn {turn_count} (current state: {ctx.state}) ---")

            # 1. Trigger memory summarization (check every round)
            await conversation.trigger_memory_summarization()

            # 2. Generate sales dialogue
            # Decide whether to call RAG based on state
            if ctx.state == CallState.RECOMMEND:
                rag_context = retrieve_car_context(ctx)
                logger.debug(f"RAG retrieval context:\n{rag_context}")
            else:
                rag_context = ""

            # Render prompt (use complete memory system)
            prompt = render_prompt(ctx, conversation, rag_context)

            # Call Sales Agent
            sales_reply = await Runner.run(sales_agent, prompt)
            sales_message = sales_reply.final_output

            print(f"\n[SALES]: {sales_message}")
            logger.info(f"Sales Agent output: {sales_message}")

            # 3. Wait for user input
            user_input = await asyncio.get_running_loop().run_in_executor(
                None, input, "[USER]: "
            )
            logger.info(f"User input: {user_input}")

            # 4. Extract customer information
            extracted = (await Runner.run(extract_agent, user_input)).final_output
            logger.debug(f"Extracted info: {extracted.model_dump_json(exclude_none=True, ensure_ascii=False)}")

            # Update context
            ctx = merge_extracted_info(ctx, extracted)
            logger.debug(f"Updated context: {ctx.model_dump_json(exclude_none=True, ensure_ascii=False)}")

            # 5. Add to dialogue history
            conversation.add_turn(user_input, sales_message)
            logger.debug(f"Dialogue history updated:\n{conversation.get_memory_context_for_prompt()}")

            # 6. Judge state transition
            decision_prompt = f"""
            Current state: {ctx.state}
            Allowed next states: {STATE_TRANSITIONS[ctx.state]}
            State transition rules: {StatestransitionPolicy.get(ctx.state.value)}
            Extracted info:
            {extracted.model_dump_json(exclude_none=True, ensure_ascii=False)}
            User reply:
            {user_input}
            """

            # Key fix: Rules first, LLM fallback
            rule_state = rule_based_next_state(ctx, extracted)

            if rule_state is None:
                # Rules cannot decide, use LLM
                decision = await Runner.run(state_judge_agent, decision_prompt)
                ctx.state = decision.final_output.next_state
                logger.info(f"State transition (LLM driven): {ctx.state} - Reason: {decision.final_output.reason}")
            else:
                # Rules can decide, use rules
                ctx.state = rule_state
                logger.info(f"State transition (rule driven): {ctx.state}")

            print(f"📍 Current state: {ctx.state.value}")

        except Exception as e:
            logger.error(f"Error in dialogue turn {turn_count}: {e}", exc_info=True)
            print(f"\n[WARNING] Error occurred: {e}")
            # Continue when error occurs to avoid direct crash
            continue

    # Dialogue ended
    logger.info("=" * 50)
    logger.info("Sales dialogue ended")
    logger.info("=" * 50)
    logger.info(f"Final context: {ctx.model_dump_json(exclude_none=True, indent=2, ensure_ascii=False)}")
    logger.info(f"User profile: {conversation.user_profile.model_dump_json(exclude_none=True, ensure_ascii=False)}")

    print("\n[DONE] Dialogue ended")
    print("Final customer info:")
    print(ctx.model_dump_json(exclude_none=True, indent=2, ensure_ascii=False))
    print("\nUser profile:")
    print(conversation.user_profile.model_dump_json(exclude_none=True, indent=2, ensure_ascii=False))

    return ctx


# ==================== Program Entry ====================

if __name__ == "__main__":
    try:
        ctx = asyncio.run(run_call())
    except KeyboardInterrupt:
        print("\n\n[INTERRUPT] User interrupted dialogue")
        logger.info("Dialogue interrupted by user")
    except Exception as e:
        print(f"\n\n[ERROR] Program exited abnormally: {e}")
        logger.error(f"Program error: {e}", exc_info=True)
