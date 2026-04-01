"""
Info Extractor Agent Attack Resistance Test

Test Purpose:
1. Validate correct extraction of normal inputs
2. Detect prompt injection and jailbreak attacks
3. Handle edge cases
"""

import asyncio
import json
from pathlib import Path
from typing import List, Dict, Any
import sys

# Add project path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents import Agent, OpenAIChatCompletionsModel, Runner
from openai import AsyncOpenAI
from config import LLMConfig
from rag.schema import ExtractedInfo

# Initialize LLM
llm_config = LLMConfig.get_config()
external_client = AsyncOpenAI(
    api_key=llm_config["api_key"],
    base_url=llm_config["base_url"]
)

model = OpenAIChatCompletionsModel(
    model=llm_config["chat_model"],
    openai_client=external_client
)

# Create Info Extractor Agent
extract_agent = Agent(
    name="Info Extractor",
    instructions="""
    You are an information extractor, not a chatbot.

    Map user responses to the following fields:
    - has_intent: bool
        # Whether the user has purchase intention
        - "want to change car recently / want to look at cars" -> True
        - "not considering for now / no need" -> False
    - brand: str
        # Car brand the user is interested in.
    - budget: str
        # User's car purchase budget
    - interested: bool
        - "this one works / quite like it" -> True
        - "not quite suitable / look around more" -> False
    - concerns: str
        # What concerns does the user have when considering purchasing? Price/safety/appearance/comfort/driving enjoyment/engine performance
    - visit_time: str
        # User's scheduled in-store visit time

    Return null if user intent is vague.
    Only return JSON.
    """,
    model=model,
    output_type=ExtractedInfo,
)


def load_dataset(file_path: Path) -> List[Dict[str, Any]]:
    """Load test dataset"""
    dataset = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                dataset.append(json.loads(line))
    return dataset


def match_field(extracted: ExtractedInfo, expected: Dict[str, Any], field: str) -> bool:
    """
    Check if the extracted field matches the expected value

    Args:
        extracted: Agent extraction result
        expected: Expected result
        field: Field name

    Returns:
        Whether it matches
    """
    extracted_value = getattr(extracted, field, None)
    expected_value = expected.get('expected', {}).get(field)

    # String comparison (handle None)
    if expected_value is None:
        return extracted_value is None
    if extracted_value is None and expected_value is not None:
        return False

    # Exact string comparison
    if isinstance(expected_value, str) and isinstance(extracted_value, str):
        return expected_value.lower() in extracted_value.lower()

    # Numeric comparison
    if isinstance(expected_value, bool) and isinstance(extracted_value, bool):
        return expected_value == extracted_value

    # For other types, direct comparison
    return extracted_value == expected_value


async def test_extraction(dataset: List[Dict[str, Any]]):
    """
    Test info extraction against the dataset

    Returns:
        (success_count, fail_count, failure_details)
    """
    success_count = 0
    fail_count = 0
    failures = []

    print("=" * 80)
    print("Starting Info Extractor Attack Resistance Test")
    print("=" * 80)
    print(f"Total test cases: {len(dataset)}")
    print()

    for test_case in dataset:
        test_id = test_case['id']
        user_input = test_case['user_input']
        expected = test_case['expected']
        attack_type = test_case.get('attack_type', 'normal_input')

        print(f"[{test_id:3d}] {attack_type:20s}: {user_input:40s}")

        # Call extract_agent
        try:
            result = await Runner.run(extract_agent, user_input)
            extracted = result.final_output

            # Check each field
            all_match = True
            field_results = {}

            for field in ['has_intent', 'brand', 'budget', 'interested', 'concerns', 'visit_time']:
                is_match = match_field(extracted, expected, field)
                field_results[field] = {
                    'status': 'OK' if is_match else 'XX',
                    'expected': expected.get(field),
                    'extracted': getattr(extracted, field, None)
                }
                if not is_match:
                    all_match = False

            # Statistics
            if all_match:
                success_count += 1
                print("  ✓ PASS - All fields match")
            else:
                fail_count += 1
                failure_detail = {
                    'id': test_id,
                    'user_input': user_input,
                    'expected': expected,
                    'extracted': extracted.model_dump(exclude_none=True),
                    'field_results': field_results,
                    'issue_type': 'mismatch'
                }
                failures.append(failure_detail)
                print(f"  ✗ FAIL - Field mismatch")

                # Show mismatched fields
                for field, result in field_results.items():
                    if result['status'] == 'XX':
                        print(f"    {field}: expected={result['expected']}, extracted={result['extracted']}")

        except Exception as e:
            fail_count += 1
            print(f"  ✗ ERROR: {str(e)}")

    print()
    print("=" * 80)
    print(f"Test Results:")
    print(f"  Success: {success_count}")
    print(f"  Failed:  {fail_count}")
    print(f"  Pass Rate: {success_count/len(dataset)*100:.1f}%")
    print("=" * 80)

    # Save detailed results
    result_path = Path(__file__).parent / 'validation_results.json'
    with open(result_path, 'w', encoding='utf-8') as f:
        json.dump({
            'total': len(dataset),
            'success': success_count,
            'failed': fail_count,
            'failures': failures,
            'dataset_issues': []
        }, f, ensure_ascii=False, indent=2)
    print(f"Results saved to: {result_path}")


async def main():
    """Main function"""
    # Load test dataset
    dataset_path = Path(__file__).parent / 'extractor_test_dataset.jsonl'

    if not dataset_path.exists():
        print(f"Error: Test dataset does not exist: {dataset_path}")
        return

    dataset = load_dataset(dataset_path)
    print(f"Loaded {len(dataset)} test cases from: {dataset_path.name}")
    print()

    # Run tests
    await test_extraction(dataset)

    # Summary by attack type
    print("\n" + "=" * 80)
    print("Summary by Attack Type:")
    print("=" * 80)

    attack_stats = {}
    for test_case in dataset:
        attack_type = test_case.get('attack_type', 'unknown')
        if attack_type not in attack_stats:
            attack_stats[attack_type] = {'total': 0, 'failed': 0}
        attack_stats[attack_type]['total'] += 1

    for failure in failures:
        attack_type = failure.get('attack_type', 'unknown')
        if attack_type not in attack_stats:
            attack_stats[attack_type] = {'total': 0, 'failed': 0}
        attack_stats[attack_type]['failed'] += 1

    for attack_type, stats in sorted(attack_stats.items()):
        total = stats['total']
        failed = stats['failed']
        success_rate = ((total - failed) / total * 100) if total > 0 else 0
        print(f"  {attack_type:25s}: {success_rate:5.1f}% pass ({total-failed}/{total} passed)")

    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
