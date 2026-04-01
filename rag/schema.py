from pydantic import BaseModel
from typing import List, Optional
from enum import Enum

class CallState(str, Enum):
    OPENING = "opening"  # Opening greeting
    ASK_INTENT = "ask_intent"  # Ask purchase intent
    ASK_BRAND_BUDGET = "ask_brand_budget"  # Ask purchase intent brand and budget
    RECOMMEND = "recommend"  # Recommend vehicle model stage
    ASK_CONCERNS = "ask_concerns"  # If not interested in recommended models, ask purchase concerns
    PROMOTION = "promotion"  # Introduce purchase activities, promotion activities, offer favorable conditions, try to continue persuading customers
    SCHEDULE_VISIT = "schedule_visit"  # Schedule offline test drive or further meeting
    END = "end"  # End stage

class CallContext(BaseModel):
    state: CallState = CallState.OPENING
    has_intent: Optional[bool] = None
    brand: Optional[str] = None
    budget: Optional[str] = None
    interested: Optional[bool] = None
    concerns: Optional[str] = None
    has_real_difficulty: Optional[bool] = None
    promotion_is_valid: Optional[bool] = None
    visit_time: Optional[str] = None
    visit_store: Optional[str] = None

class CarProfile(BaseModel):
    model: str                  # Vehicle model name, such as "BYD Song PLUS DM-i"
    brand: str                  # Brand
    price_low: float            # Lowest price (ten thousand)
    price_high: float           # Highest price (ten thousand)

    tags: List[str] = []        # Tags: SUV / Hybrid / Home
    selling_points: List[str]   # Core selling points (for Sales Agent)

    target_users: Optional[str] = None  # Target user group description


class ExtractedInfo(BaseModel):
    has_intent: Optional[bool] = None  # Whether has purchase intent
    brand: Optional[str] = None  # Interested brand, dictionary, exhaustive car brands
    budget: Optional[str] = None  # Purchase budget
    interested: Optional[bool] = None  # Whether interested in recommended model, exhaustive vague expressions, system prompt
    concerns: Optional[str] = None  # What concerns about recommended model, money/time/family decision
    has_real_difficulty: Optional[bool] = None  # Whether has realistic concerns, money/time/family decision, or purely procrastination, unwilling
    promotion_is_valid: Optional[bool] = None  # Whether promotion for concerns is successful
    visit_time: Optional[str] = None

class Promotion(BaseModel):
    name: str
    description: str
    valid_models: List[str]
    conditions: Optional[str] = None

class PromptSpec(BaseModel):
    '''
    PromptSpec: One speech strategy per state
    '''
    role: str                    # Who you are
    goal: str                    # Current round goal
    constraints: List[str]       # What cannot do
    suggested_phrases: List[str] # Reference phrases (not verbatim)
    exit_condition: str          # When to end this round

# ==================== User Profile and Memory System ====================

class UserProfile(BaseModel):
    """User profile - Store user's basic information and preferences"""
    name: Optional[str] = None          # User name
    gender: Optional[str] = None         # Gender
    age: Optional[str] = None            # Age
    occupation: Optional[str] = None       # Occupation/industry
    personality: Optional[str] = None      # Personality traits
    preferences: Optional[str] = None     # Preferences (such as value for money, pursue brand, focus on safety, etc.)
    background: Optional[str] = None      # Project background (such as existing vehicle, family members, etc.)
    constraints: Optional[str] = None     # Common constraints (such as time limits, budget limits, etc.)
    key_decisions: Optional[str] = None    # Key decisions (such as previous choice tendencies)
    terminology_mapping: Optional[dict] = None  # Important terminology mapping (user may use different expressions to refer to same thing)

class LongTermMemorySummary(BaseModel):
    """Long-term memory summary - Dialogue summary exceeding short-term memory"""
    summary: str                      # Dialogue content summary
    turn_range: str                    # Covered dialogue turn range
    key_points: List[str] = []        # Key information points
    timestamp: Optional[str] = None      # Generation time
