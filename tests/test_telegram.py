"""
LinkedIn Job Monitor Bot - Telegram Client Tests

Unit tests for the telegram_client module with mocked API calls.
"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from telegram_client import TelegramClient


class TestTelegramClientInit:
    """Tests for TelegramClient initialization."""
    
    def test_init_with_valid_credentials(self):
        """Test initialization with valid credentials."""
        client = TelegramClient("test_token", "test_chat_id")
        
        assert client.bot_token == "test_token"
        assert client.chat_id == "test_chat_id"
    
    def test_init_raises_without_token(self):
        """Test initialization raises error without token."""
        with pytest.raises(ValueError, match="token is required"):
            TelegramClient("", "test_chat_id")
    
    def test_init_raises_without_chat_id(self):
        """Test initialization raises error without chat ID."""
        with pytest.raises(ValueError, match="chat ID is required"):
            TelegramClient("test_token", "")


class TestSendMessage:
    """Tests for send_message method."""
    
    @patch.object(TelegramClient, '_run_async')
    def test_send_message_success(self, mock_run_async):
        """Test successful message sending."""
        mock_run_async.return_value = None
        
        client = TelegramClient("test_token", "test_chat_id")
        result = client.send_message("Test message")
        
        assert result is True
        mock_run_async.assert_called_once()
    
    @patch.object(TelegramClient, '_run_async')
    def test_send_message_with_retry(self, mock_run_async):
        """Test message sending with retry on network error."""
        from telegram.error import NetworkError
        
        # First call fails, second succeeds
        mock_run_async.side_effect = [NetworkError("Connection failed"), None]
        
        client = TelegramClient("test_token", "test_chat_id")
        result = client.send_message("Test message", retries=2)
        
        assert result is True
        assert mock_run_async.call_count == 2


class TestSendJobAlert:
    """Tests for send_job_alert method."""
    
    @patch.object(TelegramClient, 'send_message')
    def test_send_job_alert_success(self, mock_send):
        """Test successful job alert sending."""
        mock_send.return_value = True
        
        job_data = {
            "linkedin_job_id": "123456789",
            "title": "Software Engineer",
            "company": "Google",
            "location": "Bangalore, India",
            "seniority_level": "Entry Level",
            "employment_type": "Full-time",
            "posted_date": "2024-01-15",
            "job_url": "https://www.linkedin.com/jobs/view/123456789"
        }
        
        client = TelegramClient("test_token", "test_chat_id")
        result = client.send_job_alert(job_data)
        
        assert result is True
        mock_send.assert_called_once()
        
        # Check message contains job info
        call_args = mock_send.call_args
        message = call_args[0][0]
        assert "Software Engineer" in message
        assert "Google" in message


class TestSendStatusMessage:
    """Tests for send_status_message method."""
    
    @patch.object(TelegramClient, 'send_message')
    def test_send_status_message_success(self, mock_send):
        """Test successful status message sending."""
        mock_send.return_value = True
        
        client = TelegramClient("test_token", "test_chat_id")
        result = client.send_status_message(
            total_jobs=100,
            location="India",
            status_message="No new jobs",
            next_check_minutes=30
        )
        
        assert result is True
        mock_send.assert_called_once()


class TestSendErrorAlert:
    """Tests for send_error_alert method."""
    
    @patch.object(TelegramClient, 'send_message')
    def test_send_error_alert_success(self, mock_send):
        """Test successful error alert sending."""
        mock_send.return_value = True
        
        client = TelegramClient("test_token", "test_chat_id")
        result = client.send_error_alert("Connection timeout")
        
        assert result is True
        mock_send.assert_called_once()
        
        # Check message contains error
        call_args = mock_send.call_args
        message = call_args[0][0]
        assert "Error" in message or "error" in message


class TestSendStartupMessage:
    """Tests for send_startup_message method."""
    
    @patch.object(TelegramClient, 'send_message')
    def test_send_startup_message_success(self, mock_send):
        """Test successful startup message sending."""
        mock_send.return_value = True
        
        client = TelegramClient("test_token", "test_chat_id")
        result = client.send_startup_message(
            location="India",
            poll_interval=30,
            status_interval=60,
            total_jobs=50
        )
        
        assert result is True
        mock_send.assert_called_once()


class TestSendShutdownMessage:
    """Tests for send_shutdown_message method."""
    
    @patch.object(TelegramClient, 'send_message')
    def test_send_shutdown_message_success(self, mock_send):
        """Test successful shutdown message sending."""
        mock_send.return_value = True
        
        client = TelegramClient("test_token", "test_chat_id")
        result = client.send_shutdown_message(
            total_jobs=100,
            last_check="2024-01-15 10:00:00"
        )
        
        assert result is True
        mock_send.assert_called_once()


class TestTestConnection:
    """Tests for test_connection method."""
    
    @patch.object(TelegramClient, 'send_message')
    @patch.object(TelegramClient, '_run_async')
    def test_test_connection_success(self, mock_run_async, mock_send):
        """Test successful connection test."""
        # Mock bot info
        mock_bot_info = Mock()
        mock_bot_info.username = "test_bot"
        mock_bot_info.first_name = "Test Bot"
        mock_run_async.return_value = mock_bot_info
        mock_send.return_value = True
        
        client = TelegramClient("test_token", "test_chat_id")
        result = client.test_connection()
        
        assert result["success"] is True
        assert result["bot_username"] == "test_bot"
        assert result["message_sent"] is True
    
    @patch.object(TelegramClient, '_run_async')
    def test_test_connection_failure(self, mock_run_async):
        """Test connection test failure."""
        mock_run_async.side_effect = Exception("Connection failed")
        
        client = TelegramClient("test_token", "test_chat_id")
        result = client.test_connection()
        
        assert result["success"] is False
        assert "error" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
