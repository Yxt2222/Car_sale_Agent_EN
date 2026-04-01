# Test Guide

## Quick Start

### 1. Run Single Test File

```bash
cd "d:\PythonProgramming\Aitherpath MLE\car_sales_project"
python tests/test_retriever.py
```

### 2. Use pytest to Run (Recommended)

```bash
# Install pytest
pip install pytest

# Run all tests
pytest tests/ -v

# Run specific test
pytest tests/test_retriever.py::test_retrieve_volvo -v
```

### 3. Run Tests Directly with Python Command

```bash
python -c "import sys; sys.path.insert(0, '.'); from tests.test_retriever import test_retrieve_volvo; test_retrieve_volvo()"
```

## Test Structure

### tests/test_retriever.py

| Test Category | Test Function | Test Content |
|--------------|---------------|--------------|
| Budget parsing | `test_extract_budget_range()` | Parse 150,000-200,000 format |
| Budget parsing | `test_extract_budget_single()` | Parse 500,000 single budget |
| Budget parsing | `test_extract_budget_zuoyou()` | Parse 40,000 approx budget |
| Budget parsing | `test_extract_budget_invalid()` | Handle invalid budget |
| Tag extraction | `test_extract_tags_electric()` | Extract electric vehicle tags |
| Tag extraction | `test_extract_tags_suv()` | Extract SUV tags |
| Retrieval | `test_retrieve_by_brand()` | Retrieve by brand |
| Retrieval | `test_retrieve_by_price()` | Retrieve by price |
| Retrieval | `test_retrieve_combined()` | Brand+price combined retrieval |
| Retrieval | `test_retrieve_volvo()` | Volvo brand retrieval |
| Formatting | `test_format_for_llm()` | LLM context formatting |
| Full pipeline | `test_full_pipeline()` | End-to-end retrieval pipeline |

## Writing New Tests

### Test Function Template

```python
def test_your_test_case():
    """
    Test description

    Verification points:
    - Expected result 1
    - Expected result 2
    """
    # 1. Prepare test data
    ctx = CallContext(
        state=CallState.RECOMMEND,
        brand="Test Brand",
        budget="Test Budget"
    )

    # 2. Execute function being tested
    result = retrieve_cars(ctx, top_k=2)

    # 3. Verify results
    assert len(result) > 0, "Result cannot be empty"
    assert all("Test Brand" in c.brand for c in cars), "Brand should match"

    # 4. Print results (optional)
    print(f"✓ Test passed: Found {len(result)} results")
```

### Common Assertions

| Assertion Type | Example | Description |
|----------------|---------|-------------|
| Non-empty assertion | `assert result is not None` | Result should not be None |
| Length assertion | `assert len(cars) > 0` | At least 1 result |
| Content assertion | `assert "keyword" in text` | Contains expected content |
| Condition assertion | `assert all(c.brand == "Brand" for c in cars)` | All results satisfy condition |
| Range assertion | `assert 0 < x < 10` | Value is in expected range |

## Testing Recommendations

### 1. Test Edge Cases
```python
# Minimum budget
ctx = CallContext(budget="around 100,000")

# Maximum budget
ctx = CallContext(budget="around 1,000,000")

# Special formats
ctx = CallContext(budget="15~20")
ctx = CallContext(budget="50w")
```

### 2. Test Invalid Inputs
```python
# Empty input
ctx = CallContext(brand="", budget="")

# Invalid brand
ctx = CallContext(brand="Non-existent Brand", budget="200,000")

# Invalid budget format
ctx = CallContext(budget="just looking around")
```

### 3. Test Data Consistency
```python
# Verify specific brand car count in database
db = get_database()
audi_cars = db.search_by_brand("Audi")
assert len(audi_cars) == 3  # Should be 3 Audi models

# Verify price range
for car in audi_cars:
    assert 0 < car.price_low < 100
    assert 0 < car.price_high < 100
```

## Common Issues

### Q1: ModuleNotFoundError: No module named 'rag'

**Cause**: Python cannot find project modules

**Solution**:
```bash
# Method 1: Set PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:$(pwd)"  # Linux/Mac
set PYTHONPATH=%CD%;  # Windows

# Method 2: Run in project directory
cd "Project Root Directory"
python tests/test_retriever.py

# Method 3: Use -c parameter
python -c "import sys; sys.path.insert(0, '.'); from tests.test_retriever import *; ..."
```

### Q2: AssertionError

**Cause**: Test assertion failed

**Solution**: Check if test data and expected results match, modify test or code

### Q3: Tests Pass but Actual Run Has Issues

**Cause**: Test scenarios not fully covered

**Solution**: Add more edge test cases

## Continuous Integration

### Using pytest Configuration File

Create `pytest.ini`:
```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -v --tb=short
```

### Run Tests and Generate Reports

```bash
# Generate HTML report
pytest tests/ --html=report.html

# Generate coverage report
pytest tests/ --cov=rag --cov-report=html
```

## Running Examples

```bash
# Complete test process
python tests/test_retriever.py

# Only test Volvo retrieval
python -c "import sys; sys.path.insert(0, '.'); from tests.test_retriever import test_retrieve_volvo; test_retrieve_volvo()"

# Only test budget parsing
python -c "import sys; sys.path.insert(0, '.'); from tests.test_retriever import test_extract_budget_range; test_extract_budget_range()"
```
