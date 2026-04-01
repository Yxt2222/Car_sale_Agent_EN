# tests/test_retriever.py

from rag.schema import CallContext, CallState
from rag.retriever import (
    build_car_query,
    retrieve_cars,
    format_cars_for_llm,
    retrieve_car_context,
    extract_budget_from_string,
    extract_tags_from_query,
)


# ==================== Budget Parsing Tests ====================

def test_extract_budget_range():
    """Test budget range parsing"""
    # Format: 150,000-200,000
    result = extract_budget_from_string("150,000-200,000")
    assert result is not None
    assert result == (15.0, 20.0)
    print("✓ test_extract_budget_range: 150,000-200,000 -> (15.0, 20.0)")

def test_extract_budget_single():
    """Test single budget parsing"""
    # Format: 500k
    result = extract_budget_from_string("500k")
    assert result is not None
    min_price, max_price = result
    assert min_price == 45.0  # 50 - 5
    assert max_price == 55.0  # 50 + 5
    print("✓ test_extract_budget_single: 500k -> (45.0, 55.0)")

def test_extract_budget_zuoyou():
    """Test 'around' budget parsing"""
    result = extract_budget_from_string("around 40")
    assert result is not None
    min_price, max_price = result
    assert min_price == 35.0  # 40 - 5
    assert max_price == 45.0  # 40 + 5
    print("✓ test_extract_budget_zuoyou: around 40 -> (35.0, 45.0)")

def test_extract_budget_invalid():
    """Test invalid budget"""
    result = extract_budget_from_string("just looking around")
    assert result is None
    print("✓ test_extract_budget_invalid: 'just looking around' -> None")


# ==================== Tag Extraction Tests ====================

def test_extract_tags_electric():
    """Test electric vehicle tag extraction"""
    tags = extract_tags_from_query("I want an electric car")
    assert "纯电动" in tags
    print(f"✓ test_extract_tags_electric: 'electric car' -> {tags}")

def test_extract_tags_suv():
    """Test SUV tag extraction"""
    tags = extract_tags_from_query("want an SUV")
    assert "SUV" in tags
    print(f"✓ test_extract_tags_suv: 'SUV' -> {tags}")


# ==================== Retrieval Function Tests ====================

def test_retrieve_by_brand():
    """Test retrieval by brand"""
    ctx = CallContext(
        state=CallState.RECOMMEND,
        brand="Audi",
        budget=None
    )

    cars = retrieve_cars(ctx, top_k=3)

    print("=== test_retrieve_by_brand ===")
    for c in cars:
        print(f"  {c.model} - {c.brand} - {c.price_low}-{c.price_high},000")

    assert len(cars) > 0
    assert all(c.brand == "Audi" for c in cars)
    print("✓ test_retrieve_by_brand: All results are Audi")

def test_retrieve_by_price():
    """Test retrieval by price"""
    ctx = CallContext(
        state=CallState.RECOMMEND,
        brand=None,
        budget="400,000-500,000"
    )

    cars = retrieve_cars(ctx, top_k=3)

    print("=== test_retrieve_by_price ===")
    for c in cars:
        print(f"  {c.model} - {c.price_low}-{c.price_high},000")

    assert len(cars) > 0
    # Verify price is in range
    for c in cars:
        # Price range should overlap with budget
        assert c.price_low <= 50 and c.price_high >= 40
    print("✓ test_retrieve_by_price: Price is within budget range")

def test_retrieve_combined():
    """Test combined retrieval (brand+price)"""
    ctx = CallContext(
        state=CallState.RECOMMEND,
        brand="BYD",
        budget="150,000-200,000"
    )

    cars = retrieve_cars(ctx, top_k=2)

    print("=== test_retrieve_combined ===")
    for c in cars:
        print(f"  {c.model} - {c.price_low}-{c.price_high},000")

    assert len(cars) > 0
    # Verify brand matches
    assert all("BYD" in c.brand for c in cars)
    # Verify price is in range
    for c in cars:
        assert c.price_low <= 20 and c.price_high >= 15
    print("✓ test_retrieve_combined: Brand and price both match")

def test_retrieve_volvo():
    """Test Volvo brand retrieval"""
    ctx = CallContext(
        state=CallState.RECOMMEND,
        brand="Volvo",
        budget="around 400,000"
    )

    cars = retrieve_cars(ctx, top_k=3)

    print("=== test_retrieve_volvo ===")
    for c in cars:
        print(f"  {c.model} - {c.price_low}-{c.price_high},000 - {c.tags}")

    assert len(cars) > 0
    # Verify brand matches
    assert all("Volvo" in c.brand for c in cars)
    # Verify price is within parsed range (35-45)
    for c in cars:
        assert c.price_low <= 45 and c.price_high >= 35
    print("✓ test_retrieve_volvo: Volvo retrieval works normally")


# ==================== Formatting Tests ====================

def test_format_for_llm():
    """Test LLM context formatting"""
    ctx = CallContext(
        state=CallState.RECOMMEND,
        brand="Audi",
        budget="around 400,000"
    )

    cars = retrieve_cars(ctx, top_k=1)
    text = format_cars_for_llm(cars)

    print("=== test_format_for_llm ===")
    print(text)

    # Verify formatted content
    assert "Model" in text or "[Model]" in text
    assert "Price" in text or "[Price]" in text
    assert "Selling Points" in text or "[Selling Points]" in text
    print("✓ test_format_for_llm: Formatting is correct")

def test_full_pipeline():
    """Test complete retrieval pipeline"""
    ctx = CallContext(
        state=CallState.RECOMMEND,
        brand="Tesla",
        budget="300,000-400,000"
    )

    context = retrieve_car_context(ctx)

    print("=== test_full_pipeline ===")
    print(context)

    assert context.strip() != ""
    assert "Tesla" in context
    print("✓ test_full_pipeline: Complete pipeline works normally")


# ==================== Run All Tests ====================

if __name__ == "__main__":
    print("=" * 50)
    print("Running RAG Retrieval Module Tests")
    print("=" * 50)

    # Budget parsing tests
    print("\n【Budget Parsing Tests】")
    test_extract_budget_range()
    test_extract_budget_single()
    test_extract_budget_zuoyou()
    test_extract_budget_invalid()

    # Tag extraction tests
    print("\n【Tag Extraction Tests】")
    test_extract_tags_electric()
    test_extract_tags_suv()

    # Retrieval function tests
    print("\n【Retrieval Function Tests】")
    test_retrieve_by_brand()
    test_retrieve_by_price()
    test_retrieve_combined()
    test_retrieve_volvo()

    # Formatting tests
    print("\n【Formatting Tests】")
    test_format_for_llm()

    # Full pipeline test
    print("\n【Full Pipeline Test】")
    test_full_pipeline()

    print("\n" + "=" * 50)
    print("All Tests Completed!")
    print("=" * 50)
