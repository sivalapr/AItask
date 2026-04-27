#!/usr/bin/env python3
"""
Customer Support Message Classifier

Main entry point for the support ticket classification system.
Processes messages from command line, JSON files, or standard input.
"""

import json
import sys
import argparse
import logging
from pathlib import Path
from classifier import TaskAIRole

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_messages_from_file(file_path: str) -> list:
    """
    Load messages from a JSON file.

    Args:
        file_path: Path to JSON file containing messages

    Returns:
        List of messages
    """
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)

        if isinstance(data, list):
            return data
        elif isinstance(data, dict) and "messages" in data:
            return data["messages"]
        else:
            raise ValueError("JSON must contain list of messages or dict with 'messages' key")

    except FileNotFoundError:
        logger.error(f"File not found: {file_path}")
        sys.exit(1)
    except json.JSONDecodeError:
        logger.error(f"Invalid JSON in file: {file_path}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Error loading messages: {str(e)}")
        sys.exit(1)


def save_results(results: list, output_file: str) -> None:
    """
    Save classification results to JSON file.

    Args:
        results: List of classification results
        output_file: Path to output file
    """
    try:
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)
        logger.info(f"Results saved to {output_file}")
    except Exception as e:
        logger.error(f"Error saving results: {str(e)}")
        sys.exit(1)


def print_results(results: list) -> None:
    """
    Print results in a formatted table.

    Args:
        results: List of classification results
    """
    print("\n" + "="*80)
    print("CLASSIFICATION RESULTS")
    print("="*80 + "\n")

    successful = [r for r in results if r.get("success", False)]
    failed = [r for r in results if not r.get("success", False)]

    if successful:
        print(f"Successfully classified: {len(successful)}/{len(results)}\n")
        for i, result in enumerate(successful, 1):
            print(f"{i}. Message: {result['message'][:60]}...")
            print(f"   Category: {result['category']}")
            print(f"   Priority: {result['priority']}\n")

    if failed:
        print(f"\nFailed to classify: {len(failed)} messages\n")
        for i, result in enumerate(failed, 1):
            print(f"{i}. Message: {result['message'][:60]}...")
            print(f"   Error: {result.get('error', 'Unknown error')}\n")

    print("="*80 + "\n")

    # Print JSON output
    print("JSON Output:")
    print(json.dumps(successful, indent=2))


def main():
    """Main entry point for the CLI."""
    parser = argparse.ArgumentParser(
        description="Classify customer support messages using OpenAI API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Classify messages from JSON file
  python main.py --file messages.json

  # Classify single message
  python main.py --message "My payment got deducted but service is not activated"

  # Classify messages and save output
  python main.py --file messages.json --output results.json

  # Use different OpenAI model
  python main.py --file messages.json --model gpt-4
        """
    )

    parser.add_argument(
        "--file",
        type=str,
        help="Path to JSON file containing messages to classify"
    )
    parser.add_argument(
        "--message",
        type=str,
        help="Single message to classify"
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Path to save classification results as JSON"
    )
    parser.add_argument(
        "--model",
        type=str,
        default="gpt-3.5-turbo",
        help="OpenAI model to use (default: gpt-3.5-turbo)"
    )
    parser.add_argument(
        "--api-key",
        type=str,
        help="OpenAI API key (uses OPENAI_API_KEY env var if not provided)"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Validate input
    if not args.file and not args.message:
        parser.print_help()
        logger.error("Please provide either --file or --message argument")
        sys.exit(1)

    # Load messages
    messages = []
    if args.file:
        logger.info(f"Loading messages from file: {args.file}")
        messages = load_messages_from_file(args.file)
    elif args.message:
        messages = [args.message]

    if not messages:
        logger.error("No messages to classify")
        sys.exit(1)

    logger.info(f"Loaded {len(messages)} message(s)")

    # Initialize classifier
    try:
        classifier = TaskAIRole(api_key=args.api_key, model=args.model)
    except Exception as e:
        logger.error(f"Failed to initialize classifier: {str(e)}")
        logger.error("Please ensure OPENAI_API_KEY environment variable is set")
        sys.exit(1)

    # Classify messages
    logger.info("Starting classification...")
    results = classifier.classify_messages(messages)

    # Filter for output (only successful classifications)
    output_results = [r for r in results if r.get("success", False)]

    # Save results if requested
    if args.output:
        save_results(output_results, args.output)

    # Print results
    print_results(results)


if __name__ == "__main__":
    main()
