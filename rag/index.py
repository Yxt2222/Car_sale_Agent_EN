"""
RAG Index Module - Provide vehicle data access interface
Responsibilities:
1. Provide lazy-loaded singleton mode access to vehicle model data
2. Use SQL database internally for structured storage and retrieval
"""

import logging
from pathlib import Path
from typing import List, Optional

from rag.database import get_database, close_database
from rag.schema import CarProfile

# Setup logging
logger = logging.getLogger(__name__)


# ==================== Module-level global variables (lazy loading) ====================
car_profiles: Optional[List[CarProfile]] = None  # Vehicle model profile list


# ==================== Data loading functions ====================

def _default_data_path() -> Path:
    """Get default data file path"""
    return Path(__file__).parent / "data" / "car.jsonl"


def load_car_profiles(data_path: Optional[Path] = None) -> List[CarProfile]:
    """
    Load vehicle model data from database

    Args:
        data_path: Data file path (retain parameter for compatibility, actually use database)

    Returns:
        Vehicle model profile list
    """
    logger.debug("Loading vehicle model data from database")
    db = get_database()
    cars = db.get_all_cars()
    logger.info(f"Successfully loaded {len(cars)} vehicle models")
    return cars


# ==================== Access functions ====================

def get_car_profiles(data_path: Optional[Path] = None) -> List[CarProfile]:
    """
    Get vehicle model profile list (lazy loading)

    Args:
        data_path: Data file path (retain parameter for compatibility)

    Returns:
        Vehicle model profile list
    """
    global car_profiles
    if car_profiles is None:
        logger.debug("Vehicle model data not loaded, starting to load...")
        car_profiles = load_car_profiles(data_path)
    else:
        logger.debug(f"Vehicle model data already cached, total {len(car_profiles)} vehicle models")
    return car_profiles if car_profiles else []


if __name__ == "__main__":
    # Test code
    logging.basicConfig(level=logging.INFO)

    # Get vehicle model data
    cars = get_car_profiles()

    print(f"\n=== Total loaded {len(cars)} vehicle models ===")
    for car in cars[:3]:  # Print first 3
        print(f"  {car.model} - {car.brand} - {car.price_low}-{car.price_high},000")

    # Close database
    close_database()
