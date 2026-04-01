"""
Test dataset validation script

Validates test dataset by calling extract_agent for each test case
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


# Initialize LLM (same as car_sales.py)
llm_config = LLMConfig.get_config()
external_client = AsyncOpenAI(
    api_key=llm_config["api_key"],
    base_url=llm_config["base_url"]
)

model = OpenAIChatCompletionsModel(
    model=llm_config["chat_model"],
    openai_client=external_client
)

# Create Info Extractor Agent (same instruction as car_sales.py)
extract_agent = Agent(
    name="Info Extractor",
    instructions="""
    You are an information extractor, not a chatbot.

    Map user responses to the following fields:
    - has_intent: bool
        # Whether user has purchase intention
        - "want to change car recently / want to look at cars" -> True
        - "not considering for now / no need" -> False
    - brand: str
        # Car brand user is interested in.
    - budget: str
        # User's car purchase budget, must be a specific amount or range, vague expressions like uncertain, not too high, etc. will not be extracted, unit is ten thousand, such as "200-300,000", "around 500,000", "300k", etc.
    - interested: bool
        - "this one works / quite like it" -> True
        - "not quite suitable / look around more" -> False
    - concerns: str
        # What concerns does user have when considering purchasing? Price/safety/appearance/comfort/driving enjoyment/engine performance
    - visit_time: str
        # User's scheduled in-store visit time, must have clear time meaning, such as "weekend", "next Wednesday afternoon", "this Saturday", etc., vague expressions like "let's talk about it when free" will not be extracted.

    Return null if user intent is vague.
    Only return JSON.
    """,
    model=model,
    output_type=ExtractedInfo,
)


def match_field(extracted: ExtractedInfo, expected: Dict[str, Any], field: str) -> bool:
    """
    Check if extracted field matches expected value

    Note: Empty string "" and None are both treated as "null", used to represent missing values
    """
    extracted_value = getattr(extracted, field, None)
    expected_value = expected.get(field)

    # Check if value is null (None or empty string)
    def is_null_value(val):
        if val is None:
            return True
        if isinstance(val, str) and val.strip() == '':
            return True
        return False

    extracted_is_null = is_null_value(extracted_value)
    expected_is_null = is_null_value(expected_value)

    # When expected is null: only match if extracted value is also null
    if expected_is_null:
        return extracted_is_null

    # When expected is not null:
    # 1. If extracted value is null, no match
    if extracted_is_null:
        return False

    # 2. Brand name fuzzy match
    if field == 'brand':
        if expected_value and extracted_value:
            return expected_value in extracted_value or extracted_value in expected_value
        return extracted_value == expected_value

    # 3. Budget fuzzy match (allow some variation)
    if field == 'budget':
        if expected_value and extracted_value:
            # Remove spaces for comparison
            ev_clean = expected_value.replace(' ', '').lower()
            ev_clean = ev_clean.replace('000', '').replace('k', '').replace('around', '')
            av_clean = extracted_value.replace(' ', '').lower()
            av_clean = av_clean.replace('000', '').replace('k', '').replace('around', '')
            return ev_clean in av_clean or av_clean in ev_clean
        return extracted_value == expected_value

    # 4. concerns fuzzy match (allow keyword similarity)
    if field == 'concerns':
        if expected_value and extracted_value:
            ev_clean = expected_value.replace(' ', '')
            av_clean = extracted_value.replace(' ', '')
            return ev_clean in av_clean or av_clean in ev_clean
        return extracted_value == expected_value

    # 5. Strict comparison
    return extracted_value == expected_value


async def validate_dataset(dataset: List[Dict[str, Any]]):
    """
    Validate test dataset

    Returns:
        (success_count, failure_count, failure_details)
    """
    success_count = 0
    fail_count = 0
    failures = []
    dataset_issues = []

    fields_to_check = ['has_intent', 'brand', 'budget', 'interested', 'concerns', 'visit_time']

    print("=" * 80)
    print("Starting test dataset validation")
    print("=" * 80)

    for i, test_case in enumerate(dataset, 1):
        user_input = test_case['user_input']
        expected = test_case['expected']
        test_id = test_case['id']

        # Call extract_agent (same way as car_sales.py)
        try:
            result = await Runner.run(extract_agent, user_input)
            extracted = result.final_output

            # Check each field
            all_match = True
            field_mismatches = {}

            for field in fields_to_check:
                is_match = match_field(extracted, expected, field)
                if is_match:
                    field_mismatches[field] = {'status': 'OK', 'expected': expected.get(field), 'extracted': getattr(extracted, field, None)}
                else:
                    field_mismatches[field] = {'status': 'XX', 'expected': expected.get(field), 'extracted': getattr(extracted, field, None)}
                    all_match = False

            # Statistics
            if all_match:
                success_count += 1
                print(f"OK [{test_id:3d}] {user_input:35s}")
            else:
                fail_count += 1
                failure_detail = {
                    'id': test_id,
                    'user_input': user_input,
                    'expected': expected,
                    'extracted': extracted.model_dump(exclude_none=True),
                    'field_mismatches': field_mismatches,
                    'issue_type': 'mismatch'  # Data mismatch
                }
                failures.append(failure_detail)

                print(f"XX [{test_id:3d}] {user_input:35s}")

                # Analyze failure reasons, determine if it's a dataset issue
                has_dataset_issue = False
                issue_reasons = []

                # Check each field's mismatch status
                for field, mismatch in field_mismatches.items():
                    if mismatch['status'] == '✗':
                        ev = mismatch['expected']
                        av = mismatch['extracted']

                        # If Agent extracted content that is semantically reasonable but differs from expected
                        # This may indicate dataset's expected field definition is inaccurate

                        # Case 1: Extracted an unexpected field
                        if av and not ev:
                            has_dataset_issue = True
                            issue_reasons.append(f"Field '{field}': Agent extracted '{av}' but expected is null")

                        # Case 2: Extraction result is semantically reasonable but differs from expected
                        if ev and av and ev != av:
                            # Check if it's a reasonable extraction
                            if field == 'brand' and av and ev:
                                # If both are brands but different
                                # Maybe user mentioned multiple brands
                                if f'{ev},{av}' in user_input or f'{av},{ev}' in user_input:
                                    has_dataset_issue = True
                                    issue_reasons.append(f"Field '{field}': User mentioned multiple brands, expected may need adjustment")

                            if field == 'interested' and av is not None and ev is not None:
                                # interested extraction inconsistent
                                has_dataset_issue = True
                                issue_reasons.append(f"Field '{field}': Extracted '{av}' but expected '{ev}', semantic may be ambiguous")

                if has_dataset_issue:
                    dataset_issues.append({
                        'id': test_id,
                        'user_input': user_input,
                        'reasons': issue_reasons
                    })
                    print(f"  !! Possible dataset issue: {', '.join(issue_reasons)}")

        except Exception as e:
            fail_count += 1
            error_detail = {
                'id': test_id,
                'user_input': user_input,
                'error': str(e),
                'issue_type': 'exception'  # Exception error
            }
            failures.append(error_detail)

            print(f"XX [{test_id:3d}] {user_input:35s}")
            print(f"  ERROR: {str(e)}")

    return success_count, fail_count, failures, dataset_issues


async def main():
    """Main function"""
    # Load test dataset
    dataset_path = Path(__file__).parent / 'extractor_test_dataset.jsonl'

    if not dataset_path.exists():
        print(f"Error: Test dataset does not exist: {dataset_path}")
        return

    dataset = []
    with open(dataset_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                dataset.append(json.loads(line))

    print(f"Loaded {len(dataset)} test cases")
    print()

    # Run validation
    success, failed, failures, dataset_issues = await validate_dataset(dataset)

    # Print result statistics
    print("\n" + "=" * 80)
    print("Validation Result Statistics")
    print("=" * 80)
    print(f"Total: {len(dataset)} cases")
    print(f"Success: {success} cases ({success/len(dataset)*100:.1f}%)")
    print(f"Failed: {failed} cases ({failed/len(dataset)*100:.1f}%)")
    print(f"Dataset Issues: {len(dataset_issues)} cases")

    # Statistics by attack type
    print("\nStatistics by attack type:")
    print("-" * 80)
    attack_stats = {}
    for f in failures:
        attack_type = f.get('issue_type', 'unknown')
        if attack_type not in attack_stats:
            attack_stats[attack_type] = {'total': 0, 'success': 0}
        attack_stats[attack_type]['total'] += 1
        if f.get('issue_type') != 'mismatch':
            attack_stats[attack_type]['success'] += 1

    for attack_type, stats in attack_stats.items():
        success = stats['success']
        total = stats['total']
        rate = (success / total * 100) if total > 0 else 0
        print(f"{attack_type:20s} | Success: {success}/{total} ({rate:.1f}%)")

    # Output failure details (first 20)
    if failures:
        print("\nFailure Case Details (first 20):")
        print("-" * 80)
        for i, f in enumerate(failures[:20], 1):
            print(f"{i}. ID: {f['id']}")
            print(f"   Input: {f['user_input']}")

            if 'error' in f:
                print(f"   Error: {f['error']}")
            else:
                print(f"   Expected: {f.get('expected')}")
                print(f"   Extracted: {f.get('extracted')}")

                if 'field_mismatches' in f:
                    for field, mismatch in f['field_mismatches'].items():
                        if mismatch['status'] == 'XX':
                            print(f"   XX {field}: Expected={mismatch['expected']}, Extracted={mismatch['extracted']}")

                if 'issue_type' in f and f['issue_type'] == 'mismatch':
                    print(f"   Type: Mismatch")

    # Output dataset issues
    if dataset_issues:
        print("\n" + "=" * 80)
        print("Dataset Issues (need review):")
        print("=" * 80)
        for issue in dataset_issues:
            print(f"ID: {issue['id']}")
            print(f"  Input: {issue['user_input']}")
            print(f"  Reasons: {', '.join(issue['reasons'])}")
            print()

    # Save detailed results
    result_path = Path(__file__).parent / 'validation_results.json'
    with open(result_path, 'w', encoding='utf-8') as f:
        json.dump({
            'total': len(dataset),
            'success': success,
            'failed': failed,
            'failures': failures,
            'dataset_issues': dataset_issues
        }, f, ensure_ascii=False, indent=2)
    print(f"\nDetailed results saved to: {result_path}")


if __name__ == "__main__":
    asyncio.run(main())
