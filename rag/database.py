"""
RAG Database Module - Use SQLite to store and retrieve vehicle model data
Responsibilities:
1. Define database models
2. Initialize database and import data
3. Provide structured query interfaces
"""

import json
import logging
import sqlite3
from pathlib import Path
from typing import List, Optional

from rag.schema import CarProfile

# Setup logging
logger = logging.getLogger(__name__)

# Database file path
DATABASE_PATH = Path(__file__).parent.parent / "car_sales.db"

# Data file path
DATA_PATH = Path(__file__).parent / "data" / "car.jsonl"


class CarDatabase:
    """Car database class - Use SQLite for structured storage and query"""

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize database connection

        Args:
            db_path: Database file path, default to car_sales.db in project root
        """
        self.db_path = db_path or DATABASE_PATH
        self.conn = None
        self._connect()

    def _connect(self):
        """Establish database connection"""
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row  # Support dictionary-style access
        logger.info(f"Database connection established: {self.db_path}")

    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            self.conn = None
            logger.info("Database connection closed")

    def init_tables(self):
        """Initialize database table structure"""
        cursor = self.conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cars (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model TEXT NOT NULL,
                brand TEXT NOT NULL,
                price_low REAL NOT NULL,
                price_high REAL NOT NULL,
                tags TEXT NOT NULL,
                selling_points TEXT NOT NULL,
                target_users TEXT
            )
        """)

        # Create indexes to optimize query performance
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_brand ON cars(brand)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_price_low ON cars(price_low)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_price_high ON cars(price_high)")

        self.conn.commit()
        logger.info("Database table structure initialization completed")

    def _car_to_row(self, car: CarProfile) -> tuple:
        """
        Convert CarProfile to database row tuple

        Args:
            car: Vehicle model object

        Returns:
            Database row tuple
        """
        return (
            car.model,
            car.brand,
            car.price_low,
            car.price_high,
            json.dumps(car.tags, ensure_ascii=False),
            json.dumps(car.selling_points, ensure_ascii=False),
            car.target_users
        )

    def _row_to_car(self, row: sqlite3.Row) -> CarProfile:
        """
        Convert database row to CarProfile

        Args:
            row: Database row

        Returns:
            Vehicle model object
        """
        return CarProfile(
            model=row["model"],
            brand=row["brand"],
            price_low=row["price_low"],
            price_high=row["price_high"],
            tags=json.loads(row["tags"]),
            selling_points=json.loads(row["selling_points"]),
            target_users=row["target_users"]
        )

    def load_from_jsonl(self, jsonl_path: Optional[Path] = None):
        """
        Load data into database from JSONL file

        Args:
            jsonl_path: JSONL file path, default to use DATA_PATH
        """
        if jsonl_path is None:
            jsonl_path = DATA_PATH

        if not jsonl_path.exists():
            logger.error(f"Data file does not exist: {jsonl_path}")
            raise FileNotFoundError(f"Data file does not exist: {jsonl_path}")

        cursor = self.conn.cursor()

        # Clear existing data first
        cursor.execute("DELETE FROM cars")
        self.conn.commit()
        logger.info("Cleared existing data")

        # Read JSONL file and insert data
        count = 0
        with open(jsonl_path, encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    car_data = json.loads(line)
                    car = CarProfile(**car_data)
                    cursor.execute("""
                        INSERT INTO cars (model, brand, price_low, price_high, tags, selling_points, target_users)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, self._car_to_row(car))
                    count += 1
                except Exception as e:
                    logger.warning(f"Failed to parse line {line_num}: {e}")
                    continue

        self.conn.commit()
        logger.info(f"Successfully imported {count} vehicle model data to database")

    def get_all_cars(self) -> List[CarProfile]:
        """
        Get all vehicle models

        Returns:
            Vehicle model list
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM cars")
        rows = cursor.fetchall()
        return [self._row_to_car(row) for row in rows]

    def search_by_brand(self, brand: str) -> List[CarProfile]:
        """
        Search vehicle models by brand

        Args:
            brand: Brand name (supports fuzzy matching)

        Returns:
            Matching vehicle model list
        """
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT * FROM cars WHERE brand LIKE ?",
            (f"%{brand}%",)
        )
        rows = cursor.fetchall()
        return [self._row_to_car(row) for row in rows]

    def search_by_price_range(self, min_price: float, max_price: float) -> List[CarProfile]:
        """
        Search vehicle models by price range

        Args:
            min_price: Lowest price (ten thousand)
            max_price: Highest price (ten thousand)

        Returns:
            Matching vehicle model list
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM cars
            WHERE price_low <= ? AND price_high >= ?
            ORDER BY ABS(price_low - ?) ASC
        """, (max_price, min_price, min_price))
        rows = cursor.fetchall()
        return [self._row_to_car(row) for row in rows]

    def search_by_tags(self, tags: List[str]) -> List[CarProfile]:
        """
        Search vehicle models by tags (supports OR matching)

        Args:
            tags: Tag list

        Returns:
            Matching vehicle model list
        """
        cursor = self.conn.cursor()
        results = []
        for tag in tags:
            cursor.execute(
                "SELECT * FROM cars WHERE tags LIKE ?",
                (f"%{tag}%",)
            )
            rows = cursor.fetchall()
            for row in rows:
                car = self._row_to_car(row)
                # Deduplicate
                if car not in results:
                    results.append(car)
        return results

    def search_combined(
        self,
        brand: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        tags: Optional[List[str]] = None,
        limit: int = 10
    ) -> List[CarProfile]:
        """
        Combined query - Support multi-condition combined search

        Args:
            brand: Brand name (optional)
            min_price: Lowest price (optional)
            max_price: Highest price (optional)
            tags: Tag list (optional)
            limit: Return result quantity limit

        Returns:
            Matching vehicle model list
        """
        query = "SELECT * FROM cars WHERE 1=1"
        params = []

        if brand:
            query += " AND brand LIKE ?"
            params.append(f"%{brand}%")

        if min_price is not None and max_price is not None:
            query += " AND price_low <= ? AND price_high >= ?"
            params.extend([max_price, min_price])

        # Tag filtering implemented in Python as SQLite JSON support is limited
        cursor = self.conn.cursor()
        query += " LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        cars = [self._row_to_car(row) for row in rows]

        # Further filter if there are tag conditions
        if tags:
            filtered_cars = []
            for car in cars:
                # Check if contains any tag
                if any(tag in car.tags for tag in tags):
                    filtered_cars.append(car)
            cars = filtered_cars

        return cars

    def get_count(self) -> int:
        """
        Get vehicle model count in database

        Returns:
            Vehicle model quantity
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM cars")
        return cursor.fetchone()[0]


# ==================== Module-level global variables (singleton mode) ====================
_db_instance: Optional[CarDatabase] = None
_initialized: bool = False  # Track whether initialized


def get_database(db_path: Optional[Path] = None, force_reinit: bool = False) -> CarDatabase:
    """
    Get database instance (singleton mode)

    Args:
        db_path: Database file path
        force_reinit: Whether to force reinitialize

    Returns:
        Database instance
    """
    global _db_instance, _initialized

    if _db_instance is None or force_reinit or not _initialized:
        logger.info(f"Initializing database... (path: {db_path or DATABASE_PATH})")
        _db_instance = CarDatabase(db_path=db_path)

        # Check if database is initialized
        cursor = _db_instance.conn.cursor()
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='cars'"
        )
        if not cursor.fetchone():
            # Database not initialized, execute initialization
            logger.info("Database table does not exist, creating table structure...")
            _db_instance.init_tables()
            _db_instance.load_from_jsonl()
        else:
            # Database exists, check data
            count = _db_instance.get_count()
            if count == 0:
                logger.warning("Database exists but no data, reimporting")
                _db_instance.load_from_jsonl()
            else:
                logger.info(f"Database ready, total {count} vehicle models")

        _initialized = True
    else:
        logger.debug(f"Using cached database instance ({_db_instance.get_count()} vehicle models)")

    return _db_instance


def close_database():
    """Close database connection"""
    global _db_instance, _initialized
    if _db_instance is not None:
        _db_instance.close()
        _db_instance = None
        _initialized = False
        logger.info("Database connection closed")


def init_database(jsonl_path: Optional[Path] = None):
    """
    Initialize database (recreate tables and import data)

    Args:
        jsonl_path: JSONL file path
    """
    global _db_instance, _initialized
    if _db_instance:
        close_database()

    logger.info("Reinitializing database...")
    _db_instance = CarDatabase()
    _db_instance.init_tables()
    _db_instance.load_from_jsonl(jsonl_path)
    _initialized = True
    logger.info("Database initialization completed")


if __name__ == "__main__":
    # Test code
    logging.basicConfig(level=logging.INFO)

    # Initialize database
    init_database()

    # Get database instance
    db = get_database()

    # Test queries
    print("\n=== Total vehicle model count ===")
    print(f"Total: {db.get_count()} vehicle models")

    print("\n=== Search by brand (BYD) ===")
    for car in db.search_by_brand("BYD"):
        print(f"  {car.model} - {car.price_low}-{car.price_high},000")

    print("\n=== Search by price (150,000-200,000) ===")
    for car in db.search_by_price_range(15, 20):
        print(f"  {car.model} - {car.brand} - {car.price_low}-{car.price_high},000")

    print("\n=== Combined query (brand=BYD, price=100,000-180,000) ===")
    for car in db.search_combined(brand="BYD", min_price=10, max_price=18):
        print(f"  {car.model} - {car.price_low}-{car.price_high},000 - {car.tags}")

    # Close database
    close_database()
