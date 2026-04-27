"""
Unit tests for the Support Ticket Classifier

Tests cover:
- Message validation
- Classification logic
- Error handling
- JSON parsing
"""

import pytest
import json
from unittest.mock import patch, MagicMock
from classifier import TaskAIRole


class TestTaskAIRole:
    """Test cases for TaskAIRole"""

    @pytest.fixture
    def classifier(self):
        """Create a classifier instance for testing"""
        return TaskAIRole(api_key="sk-test-key")

    def test_initialization(self, classifier):
        """Test classifier initialization"""
        assert classifier.model == "gpt-3.5-turbo"
        assert classifier.VALID_CATEGORIES == [
            "Billing", "Technical Issue", "Account", "General Inquiry"
        ]
        assert classifier.VALID_PRIORITIES == ["High", "Medium", "Low"]

    def test_empty_message(self, classifier):
        """Test classification of empty message"""
        result = classifier.classify_message("")
        assert result["success"] is False
        assert "error" in result

    def test_invalid_message_type(self, classifier):
        """Test classification with non-string message"""
        result = classifier.classify_message(123)
        assert result["success"] is False
        assert "error" in result

    def test_validate_classification_valid(self, classifier):
        """Test validation of valid classification"""
        valid_classification = {
            "category": "Billing",
            "priority": "High"
        }
        assert classifier._validate_classification(valid_classification) is True

    def test_validate_classification_invalid_category(self, classifier):
        """Test validation with invalid category"""
        invalid_classification = {
            "category": "Invalid Category",
            "priority": "High"
        }
        assert classifier._validate_classification(invalid_classification) is False

    def test_validate_classification_invalid_priority(self, classifier):
        """Test validation with invalid priority"""
        invalid_classification = {
            "category": "Billing",
            "priority": "Critical"
        }
        assert classifier._validate_classification(invalid_classification) is False

    def test_parse_response_valid_json(self, classifier):
        """Test parsing valid JSON response"""
        response = '{"category": "Billing", "priority": "High"}'
        result = classifier._parse_response(response)
        assert result["category"] == "Billing"
        assert result["priority"] == "High"

    def test_parse_response_json_with_whitespace(self, classifier):
        """Test parsing JSON with extra whitespace"""
        response = '  {"category": "Technical Issue", "priority": "Medium"}  '
        result = classifier._parse_response(response)
        assert result["category"] == "Technical Issue"
        assert result["priority"] == "Medium"

    def test_parse_response_invalid_json(self, classifier):
        """Test parsing invalid JSON"""
        response = "This is not JSON"
        with pytest.raises(json.JSONDecodeError):
            classifier._parse_response(response)

    def test_classify_messages_empty_list(self, classifier):
        """Test classifying empty list"""
        result = classifier.classify_messages([])
        assert result == []

    def test_classify_messages_non_list(self, classifier):
        """Test classify_messages with non-list input"""
        with pytest.raises(ValueError):
            classifier.classify_messages("not a list")

    @patch('classifier.OpenAI')
    def test_classify_message_success(self, mock_openai, classifier):
        """Test successful message classification"""
        # Mock the API response
        mock_response = MagicMock()
        mock_response.choices[0].message.content = '{"category": "Billing", "priority": "High"}'

        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        classifier.client = mock_client

        result = classifier.classify_message(
            "My payment got deducted but service is not activated"
        )

        assert result["success"] is True
        assert result["category"] == "Billing"
        assert result["priority"] == "High"
        assert "My payment" in result["message"]

    @patch('classifier.OpenAI')
    def test_classify_message_api_error(self, mock_openai, classifier):
        """Test handling of API errors"""
        from openai import APIError

        mock_client = MagicMock()
        mock_error = MagicMock(spec=APIError)
        mock_error.__class__ = APIError
        mock_client.chat.completions.create.side_effect = Exception("API Error")
        classifier.client = mock_client

        result = classifier.classify_message("Test message")

        assert result["success"] is False
        assert "error" in result

    @patch('classifier.OpenAI')
    def test_classify_message_rate_limit(self, mock_openai, classifier):
        """Test handling of rate limit errors"""
        from openai import RateLimitError

        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = Exception("Rate limit exceeded")
        classifier.client = mock_client

        result = classifier.classify_message("Test message")

        assert result["success"] is False
        assert "error" in result

    @patch('classifier.OpenAI')
    def test_classify_messages_batch(self, mock_openai, classifier):
        """Test classifying multiple messages"""
        # Mock the API response
        mock_response = MagicMock()
        mock_response.choices[0].message.content = '{"category": "Billing", "priority": "High"}'

        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        classifier.client = mock_client

        messages = [
            "My payment got deducted but service is not activated",
            "App crashes every time I login",
            "How to change my email address?"
        ]

        results = classifier.classify_messages(messages)

        assert len(results) == 3
        # Due to mocking, all will have the same response
        assert all(r["success"] is True for r in results)


class TestPromptTemplate:
    """Test cases for the classification prompt"""

    def test_prompt_includes_message(self):
        """Test that prompt template includes message placeholder"""
        classifier = TaskAIRole(api_key="sk-test-key")
        test_message = "Test support message"
        prompt = classifier.CLASSIFICATION_PROMPT.format(message=test_message)
        assert test_message in prompt

    def test_prompt_includes_categories(self):
        """Test that prompt includes all valid categories"""
        classifier = TaskAIRole(api_key="sk-test-key")
        prompt = classifier.CLASSIFICATION_PROMPT
        for category in classifier.VALID_CATEGORIES:
            assert category in prompt

    def test_prompt_includes_priorities(self):
        """Test that prompt includes all valid priorities"""
        classifier = TaskAIRole(api_key="sk-test-key")
        prompt = classifier.CLASSIFICATION_PROMPT
        for priority in classifier.VALID_PRIORITIES:
            assert priority in prompt


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
