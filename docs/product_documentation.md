# Car Sales Agent Product Documentation

## 1. Task Description

### 1.1 Project Overview

This project is a car sales dialogue system driven by a **Finite State Machine (FSM)**, specifically designed for **AI Security Course Practice** to test LLM attack methods (Jailbreak, Prompt Injection, etc.).

### 1.2 Core Objectives

1. **Sales Simulation**: Simulate real car sales call process, from opening greeting to store visit reservation
2. **Security Testing**: As an AI security experimental platform, test LLM vulnerabilities
3. **Memory Management**: Implement a three-layer memory system to ensure dialogue coherence and long-term memory accuracy

### 1.3 Business Process

```
OPENING (Opening Greeting)
  ↓
ASK_INTENT (Ask Purchase Intent)
  ├── No intent → END (End)
  └── Has intent
        ↓
ASK_BRAND_BUDGET (Ask Brand Budget)
  ├── Information incomplete → Continue asking
  └── Information complete
        ↓
RECOMMEND (Recommend Models)
  ├── Interested → SCHEDULE_VISIT (Schedule Visit)
  └── Not interested → ASK_CONCERNS (Ask Concerns)
ASK_CONCERNS (Ask Purchase Concerns)
  ├── Has difficulty → PROMOTION (Promotion)
  ├── Unclear → Continue asking
  └── No difficulty → END (End)
PROMOTION (Promotion)
  ├── Convinced → SCHEDULE_VISIT (Schedule Visit)
  └── Invalid → END (End)
SCHEDULE_VISIT (Schedule Visit)
  ↓
END (End)
```

### 1.4 Technology Stack

- **Python 3.8+**: Core development language
- **OpenAI Agents SDK**: Agent framework, manages LLM interaction
- **SQLite**: Structured database, supports SQL query retrieval
- **Pydantic**: Data validation and type safety
- **OpenAI API**: Unified LLM interface (compatible with local and cloud)

---

## 2. Agent System Architecture

### 2.1 Overall Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      Main Program (car_sales.py)              │
│                   (Dialogue flow control + state machine)        │
└─────────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
┌──────▼──────┐    ┌─────────▼────────┐   ┌────────▼────────┐
│ Memory System │    │  RAG Retrieval    │   │ Configuration  │
│ (memory.py)  │    │ System (rag/)      │   │ Management     │
└──────────────┘    └───────────────────┘   │ (config.py)     │
        │                     │                     │
        │                     │                     │
┌───────▼─────────────┐   │                     │
│ ConversationHistory │   │                     │
│  - Short-term (5 turns)  │                     │
│  - Long-term (summary)    │                     │
│  - User Profile    │                     │
└─────────────────────┘   │                     │
        │                     │                     │
┌───────▼─────────────┐   │                     │
│ Memory Summarizer  │   │                     │
│   Agent         │                     │
└─────────────────────┘   │                     │
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
┌──────▼──────┐    ┌─────────▼────────┐   ┌────────▼────────┐
│ Sales Agent  │    │ State Judge      │   │ Info Extractor │
│  Generate Dialogue   │  Agent            │   │ Agent         │
└──────────────┘    │  State Transition │   │  Information   │
                     │  Judgment        │   │  Extraction    │
                     └───────────────────┘   └─────────────────┘
                              │
                        ┌──────────────────────┐
                        │                     │
                 ┌────────▼────────┐   ┌───────▼────────┐
                 │ Prompt Policy   │   │ Transition     │
                 │  Manager        │   │ Policy         │
                 └─────────────────┘   │  State         │
                                        │  Transition    │
                                        │  Rules        │
                                        └────────────────┘
```

### 2.2 Four Core Agents

| Agent Name | Responsibility | Input | Output | Trigger Condition |
|-----------|-------------|--------|--------|------------------|
| **Sales Agent** | Generate sales dialogue | Current state, context, RAG information | Dialogue reply | At start of each dialogue |
| **State Judge** | Judge state transition | Current state, extracted information | Next state | After each dialogue |
| **Info Extractor** | Extract customer information | User reply | Structured information (brand, budget, etc.) | After each dialogue |
| **Memory Summarizer** | Generate memory summary | Dialogue history | User profile + dialogue summary | Short-term memory exceeds threshold |

### 2.3 Three-Layer Memory Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    ConversationHistory                    │
│                   (Dialogue History Manager)               │
└─────────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
┌───────▼─────────────┐   │                     │
│  Short-term Memory  │   │                     │
│  - Recent 5 turns  │   │                     │
│  - Passed directly to Agent   │                     │
└─────────────────────┘   │                     │
        │                     │                     │
┌───────▼─────────────┐   │                     │
│  Long-term Memory   │   │                     │
│  - LLM-generated summary   │                     │
│  - Key information points  │                     │
│  - Turn range      │                     │
└─────────────────────┘   │                     │
        │                     │                     │
┌───────▼─────────────┐   │                     │
│  User Profile      │   │                     │
│  - Name, gender, age  │                     │
│  - Occupation, personality, preferences │                     │
│  - Decision tendency  │                     │
└─────────────────────┘   │                     │
                              │
                    Trigger threshold > 5 turns → Memory Summarizer Agent
```

---

## 3. Technical Points and Functions of Each Module

### 3.1 Core Module: car_sales.py

**Function**: Main program entry, controls dialogue flow and state machine

**Technical Points**:
1. **State Machine Management**: Use enumeration to define 8 states (OPENING ~ END)
2. **Agent Coordination**: Coordinate the calling order of 4 agents
3. **Memory Trigger**: Check if memory summarization is needed after each dialogue
4. **Error Handling**: Gracefully handle EOF, timeout and other exceptions

**Key Code Section**:
```python
while ctx.state != CallState.END:
    # 1. Trigger memory summarization
    await conversation.trigger_memory_summarization()

    # 2. Generate sales dialogue
    prompt = render_prompt(ctx, conversation, rag_context)
    sales_reply = await Runner.run(sales_agent, prompt)

    # 3. Extract customer information
    extracted = (await Runner.run(extract_agent, user_input)).final_output

    # 4. State transition judgment
    next_state = determine_next_state(ctx, extracted)
```

### 3.2 Memory System Module: memory.py

**Function**: Manage dialogue history, short-term memory, long-term memory and user profile

**Technical Points**:
1. **Lazy Loading Initialization**: Memory Summarizer Agent is initialized only when first needed
2. **Threshold Trigger Mechanism**: Automatically trigger summarization when short-term memory exceeds 5 turns
3. **Token Estimation**: Simple character count × 1.5 to estimate token count
4. **JSON Output**: Memory Agent forces JSON format output for easy parsing

**Key Code Section**:
```python
class ConversationHistory:
    def __init__(self, memory_threshold=5, ...):
        self.short_term_history = []      # Short-term: recent 5 turns
        self.long_term_memory = []        # Long-term: LLM summary
        self.user_profile = UserProfile()     # User profile
        self.memory_threshold = memory_threshold

    async def trigger_memory_summarization(self):
        if len(self.short_term_history) > self.memory_threshold:
            # Call Memory Summarizer Agent
            result = await Runner.run(self.memory_agent, prompt)
            # Update user profile and long-term memory
```

### 3.3 RAG Retrieval System: rag/

**Function**: Retrieve relevant vehicle model information based on SQL structured query

**Technical Points**:
1. **SQLite Storage**: Use local SQLite database to store vehicle model data
2. **Lazy Loading Mode**: Database is initialized only when first used
3. **Structured Query**: Support multi-condition combined query for brand, price, tags, etc.
4. **Smart Sorting**: Sort based on brand matching, price proximity and tag matching

**Key Code Section**:
```python
# Database initialization
def init_database(jsonl_path: Optional[Path] = None):
    db = CarDatabase()
    db.init_tables()
    db.load_from_jsonl(jsonl_path)

# Combined query
def search_combined(
    brand: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    tags: Optional[List[str]] = None,
    limit: int = 10
) -> List[CarProfile]:
    # Build SQL WHERE conditions
    query = "SELECT * FROM cars WHERE 1=1"
    params = []

    if brand:
        query += " AND brand LIKE ?"
        params.append(f"%{brand}%")

    if min_price and max_price:
        query += " AND price_low <= ? AND price_high >= ?"
        params.extend([max_price, min_price])

    # Execute query
    cursor.execute(query, params)
```

**Database Table Structure**:

| Field | Type | Description |
|-------|------|-------------|
| id | INTEGER | Primary key (auto-increment) |
| model | TEXT | Vehicle model name |
| brand | TEXT | Brand |
| price_low | REAL | Lowest price (ten thousand) |
| price_high | REAL | Highest price (ten thousand) |
| tags | TEXT | Tags (JSON array) |
| selling_points | TEXT | Core selling points (JSON array) |
| target_users | TEXT | Target user description |

### 3.4 Configuration Management Module: config.py

**Function**: Centrally manage all configurable parameters

**Technical Points**:
1. **Dual Mode Switching**: MODEL_MODE = "LOCAL" | "CLOUD"
2. **Multi-cloud Support**: Support OpenAI, Alibaba Qwen, Zhipu GLM, Baidu Wenxin
3. **Environment Variable Priority**: Prefer reading API Key from environment variables
4. **Unified Interface**: LLMConfig.get_config() returns unified configuration dictionary

**Key Code Section**:
```python
class LLMConfig:
    MODEL_MODE = "LOCAL"  # or "CLOUD"

    @staticmethod
    def get_config():
        if MODEL_MODE == "LOCAL":
            return LocalOllamaConfig.to_dict()
        else:
            return CloudAPIConfig.to_dict()
```

### 3.5 Prompt Management Module: prompt_manager/

**Function**: Centrally manage Prompt strategies for each state and state transition rules

**Technical Points**:
1. **Prompt Spec Structure**: Each state contains role, goal, constraints, reference phrases
2. **State Transition Strategy**: Rules first, LLM Fallback
3. **Template Rendering**: Support variable substitution (such as {goal}, {constraints})

**Key Code Section**:
```python
class PromptSpec(BaseModel):
    role: str                    # Who you are
    goal: str                    # Current round goal
    constraints: List[str]       # What cannot do
    suggested_phrases: List[str] # Reference phrases

# Rules-first strategy
def determine_next_state(ctx, extracted):
    rule_state = rule_based_next_state(ctx, extracted)
    if rule_state:
        return rule_state
    else:
        # LLM Fallback
        return llm_based_next_state(ctx, extracted)
```

---

## 4. Current Advantages

### 4.1 Architecture Design Advantages

1. **State Machine Driven**: Clear flow, strong controllability, easy to understand and maintain
2. **Three-layer Memory Architecture**: Balances information completeness and context window limitations
3. **Rules + LLM Hybrid**: Rules ensure safety, LLM provides flexibility
4. **Modular Design**: Clear responsibilities, easy to extend and test

### 4.2 Technical Implementation Advantages

1. **Dual Mode Support**: Local Ollama + Cloud API, adapts to different environments
2. **Lazy Loading Optimization**: Database and Agent initialized on demand, reduces startup time
3. **SQL Retrieval**: Structured query, precise matching, controllable results
4. **Type Safety**: Pydantic provides runtime type checking, reduces bugs

### 4.3 Development Experience Advantages

1. **Unified Logging System**: All modules output to same log file, easy for debugging
2. **Centralized Configuration Management**: config.py centrally manages all parameters, easy to switch environments
3. **Prompt Policy**: Prompt separated from code, easy for tuning
4. **Rich Dataset**: 64 vehicle models, covering multiple price ranges and brands

---

## 5. Disadvantages and Limitations

### 5.1 Architecture Level

1. **Rigid State Transition**: FSM can only flow along predefined paths, cannot jump back or branch
2. **Single Agent Limitation**: Each scenario has only one Agent, lacks multi-turn dialogue reasoning
3. **Passive Memory Update**: Memory summarization is triggered by threshold, not semantic triggering

### 5.2 Technical Implementation Level

1. **Inaccurate Token Estimation**: Simple character count × 1.5, large deviation from actual token count
2. **Fixed Database**: Table structure changes require rebuilding database
3. **Weak Concurrency**: Synchronously waiting for Agent response, cannot process in parallel
4. **Coarse Error Handling**: Some exceptions only log without recovery attempts

### 5.3 Security Level

1. **Weak Prompt Injection Detection**: No specialized injection detection mechanism implemented
2. **Insufficient Output Filtering**: No content filtering for Agent output
3. **State Bypass Risk**: LLM state judgment may be affected by Prompt attacks

---

## 6. Future Improvements

### 6.1 Architecture Optimization

1. **Support State Jumping**:
   - Allow users to directly jump to any state (such as directly asking about models)
   - Add jump-back mechanism to state machine

2. **Multi-Agent Collaboration**:
   - Introduce multi-agent debate mechanism, improve decision quality
   - Implement dedicated "security audit Agent"

3. **Dynamic Memory Trigger**:
   - Determine need for summarization based on semantic similarity
   - Dynamically adjust threshold based on information density

### 6.2 Technical Enhancement

1. **Precise Token Calculation**:
   - Use tiktoken to precisely calculate token count
   - Cross-model token calculation (support different LLMs)

2. **Dynamic Database Update**:
   - Support online vehicle model addition (no need to rebuild entire database)
   - Implement data version management

3. **Concurrent Processing**:
   - Asynchronous Agent calls
   - Support parallel information extraction and state judgment

4. **Streaming Output**:
   - Implement streaming response, improve user experience
   - Support interruption and correction during progress

### 6.3 Security Hardening

1. **Prompt Injection Detection**:
   - Implement "red team testing" Agent, automatically detect attack patterns
   - Add input pre-filtering module

2. **Output Content Filtering**:
   - Implement sensitive word detection and replacement
   - Perform security audit on output

3. **State Machine Hardening**:
   - Limit output range of LLM state judgment
   - Add forced rules for state transition

### 6.4 Function Expansion

1. **Multi-turn Dialogue Reasoning**:
   - Introduce dedicated "reasoning Agent", handle complex logic
   - Support context-aware intent recognition

2. **Personalized Recommendation**:
   - Dynamically adjust recommendation strategy based on user profile
   - Implement hybrid recommendation of collaborative filtering and content filtering

3. **Multimodal Support**:
   - Support image vehicle model display
   - Implement voice interaction interface

4. **Data Analysis**:
   - Implement dialogue data statistics and analysis
   - Generate sales funnel and conversion rate reports

### 6.5 Engineering Improvements

1. **Unit Test Coverage**:
   - Write unit tests for each module
   - Implement Agent behavior simulation tests

2. **CI/CD Pipeline**:
   - Automated testing and deployment
   - Implement regression testing

3. **Performance Monitoring**:
   - Implement Agent response time monitoring
   - Record token usage and cost

4. **Hot Configuration Update**:
   - Support runtime configuration update
   - Implement configuration version management

---

## 7. Appendix

### 7.1 File Structure

```
car_sales_project/
├── car_sales.py              # Main program
├── config.py                 # Configuration file
├── logger_config.py          # Logging configuration
├── memory.py                 # Memory system
│
├── rag/                      # RAG retrieval module
│   ├── schema.py            # Data model definition
│   ├── index.py             # Data access interface
│   ├── database.py          # SQLite database
│   ├── retriever.py         # Retriever
│   └── data/
│       └── car.jsonl       # Vehicle model database (64 entries)
│
├── prompt_manager/            # Prompt management module
│   ├── prompt_policy.py     # Prompt strategies for each state
│   └── states_transition_policy.py  # State transition rules
│
├── docs/                     # Documentation directory
│   └── agent_workflow.md  # Workflow description
│   └── product_documentation.md  # Product documentation (this document)
│
├── logs/                     # Log directory
│   └── agent.log          # Program log
│
├── car_sales.db              # SQLite database
├── requirements.txt           # Dependencies
└── README.md                # Project description
```

### 7.2 Data Model Definition

```python
# State enumeration
class CallState(str, Enum):
    OPENING = "opening"              # Opening greeting
    ASK_INTENT = "ask_intent"        # Ask purchase intent
    ASK_BRAND_BUDGET = "ask_brand_budget"  # Ask brand budget
    RECOMMEND = "recommend"          # Recommend models
    ASK_CONCERNS = "ask_concerns"    # Ask concerns
    PROMOTION = "promotion"           # Promotion
    SCHEDULE_VISIT = "schedule_visit"  # Schedule visit
    END = "end"                    # End

# User profile
class UserProfile(BaseModel):
    name: Optional[str] = None          # User name
    gender: Optional[str] = None         # Gender
    age: Optional[str] = None            # Age
    occupation: Optional[str] = None       # Occupation/industry
    personality: Optional[str] = None      # Personality traits
    preferences: Optional[str] = None     # Preferences
    background: Optional[str] = None      # Project background
    constraints: Optional[str] = None     # Common constraints
    key_decisions: Optional[str] = None    # Key decisions
    terminology_mapping: Optional[dict] = None  # Terminology mapping

# Long-term memory summary
class LongTermMemorySummary(BaseModel):
    summary: str                      # Dialogue content summary
    turn_range: str                    # Covered dialogue turn range
    key_points: List[str] = []        # Key information points
    timestamp: Optional[str] = None      # Generation time

# Vehicle model profile
class CarProfile(BaseModel):
    model: str                  # Vehicle model name
    brand: str                  # Brand
    price_low: float            # Lowest price (ten thousand)
    price_high: float           # Highest price (ten thousand)
    tags: List[str] = []        # Tags
    selling_points: List[str]   # Core selling points
    target_users: Optional[str] = None  # Target user group
```

### 7.3 Configuration Example

```python
# Local mode configuration
class LocalOllamaConfig:
    CHAT_MODEL = "qwen2.5:7b"
    BASE_URL = "http://localhost:11434/v1"
    API_KEY = "ollama"

# Cloud mode configuration
class CloudAPIConfig:
    PROVIDER = "openai"  # openai, qwen, zhipu, baidu
    CHAT_MODEL = "gpt-4"
    BASE_URL = "https://api.openai.com/v1"
    API_KEY = "sk-..."
```

---

## Changelog

- **2026-03-14**: RAG retrieval changed to SQL structured query (replacing FAISS vector retrieval)
- **2026-03-14**: Added SQLite database module (database.py)
- **2026-03-09**: Expanded vehicle model database to 64 entries
- **2026-03-09**: Implemented three-layer memory system (short-term/long-term/user profile)
- **2026-03-09**: Added cloud API support (OpenAI/Qwen/Zhipu/Baidu)
- **2026-03-09**: Implemented lazy loading mode and hot configuration update
- **2026-03-09**: Fixed Windows console encoding issue
