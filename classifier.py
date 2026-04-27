"""
Support Ticket Classifier using OpenAI API

This module handles the classification and prioritization of customer support messages
using the OpenAI API.
"""

import json
import logging
from typing import Optional, Dict, Any
from openai import OpenAI, APIError, APIConnectionError, RateLimitError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TaskAIRole:
    """Classifies support messages into categories and priority levels using OpenAI."""

    VALID_CATEGORIES = ["Billing", "Technical Issue", "Account", "General Inquiry"]
    VALID_PRIORITIES = ["High", "Medium", "Low"]

    CLASSIFICATION_PROMPT = """You are a support ticket classifier.
Classify the given message into:
- Category: Billing, Technical Issue, Account, General Inquiry
- Priority: High, Medium, Low

Priority Guidelines:
- High: urgent or blocking issues (service down, payment problems, account access issues)
- Medium: moderate issues (feature requests, some technical problems)
- Low: general or informational queries (how-tos, documentation questions)

Return ONLY valid JSON with no additional text:
{{
 "category": "",
 "priority": ""
}}

Message: "{message}"
"""

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-3.5-turbo"):
        """
        Initialize the classifier with OpenAI API key.

        Args:
            api_key: OpenAI API key. If not provided, uses OPENAI_API_KEY env variable.
            model: Model to use for classification (default: gpt-3.5-turbo)
        """
        self.client = OpenAI(api_key=api_key)
        self.model = model
        logger.info(f"Initialized classifier with model: {self.model}")

    def classify_message(self, message: str) -> Dict[str, Any]:
        """
        Classify a single support message.

        Args:
            message: The support message to classify

        Returns:
            Dictionary containing:
                - message: Original message
                - category: Classification category
                - priority: Priority level
                - success: Whether classification was successful
                - error: Error message if unsuccessful

        Raises:
            ValueError: If message is empty or invalid
            APIError: If OpenAI API call fails
        """
        if not message or not isinstance(message, str):
            logger.error("Invalid message format")
            return {
                "message": message,
                "success": False,
                "error": "Invalid message format"
            }

        if len(message.strip()) == 0:
            logger.error("Message cannot be empty")
            return {
                "message": message,
                "success": False,
                "error": "Message cannot be empty"
            }

        try:
            logger.info(f"Classifying message: {message[:50]}...")

            # Call OpenAI API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a support ticket classifier."},
                    {"role": "user", "content": self.CLASSIFICATION_PROMPT.format(message=message)}
                ],
                temperature=0,
                max_tokens=100
            )

            # Parse response
            response_text = response.choices[0].message.content.strip()
            logger.debug(f"Raw API response: {response_text}")

            # Extract JSON from response
            classification = self._parse_response(response_text)

            # Validate classification
            if not self._validate_classification(classification):
                logger.warning(f"Invalid classification received: {classification}")
                return {
                    "message": message,
                    "success": False,
                    "error": "Invalid classification format from API"
                }

            return {
                "message": message,
                "category": classification["category"],
                "priority": classification["priority"],
                "success": True
            }

        except RateLimitError:
            logger.error("Rate limit exceeded. Please wait before retrying.")
            return {
                "message": message,
                "success": False,
                "error": "Rate limit exceeded. Please retry later."
            }
        except APIConnectionError:
            logger.error("Failed to connect to OpenAI API.")
            return {
                "message": message,
                "success": False,
                "error": "Failed to connect to OpenAI API."
            }
        except APIError as e:
            logger.error(f"OpenAI API error: {str(e)}")
            return {
                "message": message,
                "success": False,
                "error": f"API error: {str(e)}"
            }
        except Exception as e:
            logger.error(f"Unexpected error during classification: {str(e)}")
            return {
                "message": message,
                "success": False,
                "error": f"Unexpected error: {str(e)}"
            }

    def classify_messages(self, messages: list) -> list:
        """
        Classify multiple support messages.

        Args:
            messages: List of message strings to classify

        Returns:
            List of classification results
        """
        if not isinstance(messages, list):
            logger.error("Messages must be a list")
            raise ValueError("Messages must be a list")

        logger.info(f"Processing {len(messages)} messages")
        results = []

        for message in messages:
            result = self.classify_message(message)
            results.append(result)

        logger.info(f"Successfully classified {sum(1 for r in results if r.get('success', False))}/{len(results)} messages")
        return results

    def _parse_response(self, response_text: str) -> Dict[str, str]:
        """
        Parse JSON response from OpenAI API.

        Args:
            response_text: Raw response text from API

        Returns:
            Parsed JSON dictionary

        Raises:
            json.JSONDecodeError: If response is not valid JSON
        """
        try:
            # Try to parse as-is first
            return json.loads(response_text)
        except json.JSONDecodeError:
            # Try to extract JSON from response (including markdown code blocks)
            import re
            # Try to extract from markdown code blocks first
            code_block = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response_text, re.DOTALL)
            if code_block:
                try:
                    return json.loads(code_block.group(1))
                except json.JSONDecodeError:
                    pass
            
            # Try to extract any JSON object
            json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', response_text, re.DOTALL)
            if json_match:
                try:
                    return json.loads(json_match.group())
                except json.JSONDecodeError:
                    pass

            logger.error(f"Could not parse JSON from response: {response_text}")
            raise json.JSONDecodeError(
                "Invalid JSON in response",
                response_text,
                0
            )

    def _validate_classification(self, classification: Dict[str, str]) -> bool:
        """
        Validate that classification has correct category and priority.

        Args:
            classification: Classification dictionary to validate

        Returns:
            True if valid, False otherwise
        """
        if not isinstance(classification, dict):
            return False

        category = classification.get("category", "").strip()
        priority = classification.get("priority", "").strip()

        is_valid = (
            category in self.VALID_CATEGORIES and
            priority in self.VALID_PRIORITIES
        )

        if not is_valid:
            logger.warning(
                f"Invalid category or priority - "
                f"Category: {category}, Priority: {priority}"
            )

        return is_valid
