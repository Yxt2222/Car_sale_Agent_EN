"""
RAG Retriever Module - Retrieve relevant vehicle models based on user needs
Responsibilities:
1. Receive business query conditions (from CallContext)
2. Call SQL database to find matching vehicle models
3. Format results as text usable by LLM
"""

import logging
import re
from typing import List, Optional

from config import RAGConfig
from rag.database import get_database
from rag.schema import CallContext, CarProfile

# Setup logging
logger = logging.getLogger(__name__)


def extract_budget_from_string(budget_str: str) -> Optional[tuple[float, float]]:
    """
    Extract price range from budget string (unit: ten thousand)

    Args:
        budget_str: Budget string, such as "50w", "50万", "50左右", "15-20"

    Returns:
        (min_price, max_price) tuple, return None if cannot parse
    """
    if not budget_str:
        return None

    # Normalize: remove spaces, convert to lowercase
    budget_str = budget_str.strip().lower()

    # Match "15-20", "15-20万", "15~20万", "15w-20w" and other formats
    range_pattern = r'(\d+)\s*[-~]\s*(\d+)(?:w|万)?'
    range_match = re.search(range_pattern, budget_str)

    if range_match:
        try:
            min_price = float(range_match.group(1))
            max_price = float(range_match.group(2))
            # Ensure min <= max
            if min_price > max_price:
                min_price, max_price = max_price, min_price
            return (min_price, max_price)
        except (ValueError, IndexError):
            pass

    # Match "50w", "50万", "50左右", "50~" and other formats (single number)
    single_pattern = r'(\d+)(?:w|万|~|左右)?'
    single_match = re.search(single_pattern, budget_str)

    if single_match:
        try:
            center = float(single_match.group(1))
            # Parse range: allow ±5 ten thousand error
            return (max(0, center - 5), center + 5)
        except (ValueError, IndexError):
            logger.warning(f"Cannot parse budget: {budget_str}")
            return None

    logger.warning(f"Cannot parse budget string: {budget_str}")
    return None


def extract_tags_from_query(query: str) -> List[str]:
    """
    Extract tag keywords from user query

    Args:
        query: User query string

    Returns:
        List of tags
    """
    # Common car tag mapping
    tag_keywords = {
        "混动": ["混动", "混动suv", "dm-i", "dht", "混动轿车"],
        "纯电动": ["电动", "纯电", "ev", "电车", "新能源", "电动车"],
        "SUV": ["suv", "越野车", "越野", "硬派"],
        "紧凑型": ["紧凑", "小型", "a级"],
        "豪华": ["豪华", "高端", "旗舰"],
        "运动": ["运动", "操控", "驾驶乐趣"],
        "家用": ["家用", "家庭", "通勤", "日常"],
        "商务": ["商务", "行政", "公司"],
        "省油": ["省油", "油耗", "经济", "燃油"],
        "智能": ["智能", "科技", "自动驾驶", "辅助驾驶"],
        "空间": ["空间", "大空间", "宽敞", "六座", "七座"],
        "安全": ["安全", "可靠", "保值"],
    }

    query_lower = query.lower()
    matched_tags = []

    for tag, keywords in tag_keywords.items():
        for keyword in keywords:
            if keyword in query_lower:
                matched_tags.append(tag)
                break

    return matched_tags


def retrieve_cars(ctx: CallContext, top_k: Optional[int] = None) -> List[CarProfile]:
    """
    Retrieve relevant vehicle models based on dialogue context

    Args:
        ctx: Dialogue context
        top_k: Return most relevant K vehicle models, default to use configuration value

    Returns:
        Vehicle model list, sorted by relevance
    """
    if top_k is None:
        top_k = RAGConfig.TOP_K

    try:
        # Get database instance
        db = get_database()

        # Record database information
        logger.info(f"Current database has {db.get_count()} vehicle models")

        # Parse query conditions
        brand = ctx.brand if ctx.brand else None

        # Parse budget range
        budget_range = extract_budget_from_string(ctx.budget) if ctx.budget else None
        min_price, max_price = budget_range if budget_range else (None, None)

        # Extract possible tags from budget string
        tags = []
        if ctx.budget:
            tags.extend(extract_tags_from_query(ctx.budget))

        logger.info(f"[Retrieval] Brand={brand}, Budget={ctx.budget} -> Price range=({min_price}, {max_price}), Tags={tags}")

        # If there is a brand, first verify database has vehicles of that brand
        if brand:
            brand_cars = db.search_by_brand(brand)
            logger.info(f"[Retrieval] Database '{brand}' brand vehicle model count: {len(brand_cars)}")
            if brand_cars:
                logger.info(f"[Retrieval] '{brand}' brand vehicle model examples: {[f'{c.model}({c.price_low}-{c.price_high})' for c in brand_cars[:3]]}")

        # Execute combined query
        cars = db.search_combined(
            brand=brand,
            min_price=min_price,
            max_price=max_price,
            tags=tags,
            limit=top_k * 2  # Get more candidates for later sorting
        )

        logger.info(f"[Retrieval] Combined query returned {len(cars)} vehicle models")

        # Simple sorting: prioritize brand match, then price proximity
        def score_car(car: CarProfile) -> float:
            score = 0.0

            # Brand match bonus points
            if brand and brand.lower() in car.brand.lower():
                score += 100
                logger.debug(f"[Scoring] {car.model} brand match bonus +100")

            # Price proximity bonus points (higher score for price closer to budget center)
            if min_price is not None and max_price is not None:
                center = (min_price + max_price) / 2
                car_price = (car.price_low + car.price_high) / 2
                distance = abs(car_price - center)
                price_score = max(0, 50 - distance)
                score += price_score
                logger.debug(f"[Scoring] {car.model} price distance={distance:.1f}, bonus points={price_score:.1f}")

            # Tag match bonus points
            if tags:
                for tag in tags:
                    if tag in car.tags:
                        score += 10
                        logger.debug(f"[Scoring] {car.model} tag '{tag}' match bonus +10")

            return score

        # Sort by score
        cars.sort(key=score_car, reverse=True)

        # Return top_k results
        result = cars[:top_k]
        logger.info(f"[Retrieval] Finally returning {len(result)} candidate vehicle models:")
        for c in result:
            logger.info(f"[Retrieval]   - {c.model} ({c.brand}) Price: {c.price_low}-{c.price_high},000")
        return result

    except Exception as e:
        logger.error(f"Retrieval failed: {e}")
        raise


def filter_by_budget(cars: List[CarProfile], budget_range: Optional[tuple[float, float]]) -> List[CarProfile]:
    """
    Filter vehicle models by budget range

    Args:
        cars: Vehicle model list
        budget_range: (min_price, max_price) budget range, None means no limit

    Returns:
        Filtered vehicle model list
    """
    if budget_range is None:
        return cars

    min_price, max_price = budget_range
    filtered = []

    for car in cars:
        # Check if within budget range
        if min_price <= car.price_low <= max_price:
            filtered.append(car)
        # Or budget is close to model's lowest price
        elif abs(car.price_low - max_price) <= 5:
            filtered.append(car)

    return filtered


def format_cars_for_llm(cars: List[CarProfile]) -> str:
    """
    Format vehicle model list as text readable by LLM

    Args:
        cars: Vehicle model list

    Returns:
        Formatted text string
    """
    if not cars:
        logger.warning("Vehicle model list is empty")
        return ""

    blocks = []

    for car in cars:
        blocks.append(
            f"""[Model] {car.model}
[Price] {car.price_low}-{car.price_high},000
[Selling Points] {'; '.join(car.selling_points)}
"""
        )

    result = "\n".join(blocks)
    logger.debug(f"Formatted vehicle model information:\n{result}")
    return result


def retrieve_car_context(ctx: CallContext, top_k: Optional[int] = None) -> str:
    """
    Get vehicle recommendation text relevant to dialogue context

    Args:
        ctx: Dialogue context
        top_k: Return most relevant K vehicle models

    Returns:
        Formatted vehicle recommendation text
    """
    try:
        cars = retrieve_cars(ctx, top_k=top_k)
        return format_cars_for_llm(cars)
    except Exception as e:
        logger.error(f"Failed to get vehicle model context: {e}")
        return ""  # Return empty string when failed, do not interrupt dialogue


def build_car_query(ctx: CallContext) -> str:
    """
    Convert CallContext to query string (for logging and debugging)

    Args:
        ctx: Dialogue context, contains user brand preference, budget and other information

    Returns:
        Query string
    """
    parts = []

    if ctx.brand:
        parts.append(f"Brand: {ctx.brand}")

    # Parse budget range
    budget_range = extract_budget_from_string(ctx.budget) if ctx.budget else None
    if budget_range:
        min_price, max_price = budget_range
        parts.append(f"Price Range: {min_price},{max_price},000")
    else:
        # If cannot parse budget, try original format
        if ctx.budget:
            parts.append(f"Budget: {ctx.budget}")

    query = ", ".join(parts)
    logger.debug(f"Build retrieval query: {query}")
    return query


# Following functions retained for compatibility
def filter_by_price_range(cars: List[CarProfile], min_price: float, max_price: float) -> List[CarProfile]:
    """
    Filter vehicle models by price range

    Args:
        cars: Vehicle model list
        min_price: Lowest price
        max_price: Highest price

    Returns:
        Filtered vehicle model list
    """
    return filter_by_budget(cars, (min_price, max_price))
