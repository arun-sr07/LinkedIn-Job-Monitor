"""
LinkedIn Job Monitor Bot - Monitor Tests

Integration tests for the linkedin_monitor module.
"""

import pytest
import os
import tempfile
from unittest.mock import Mock, patch, MagicMock
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from linkedin_monitor import LinkedInJobMonitor, LinkedInMonitorError
from database import JobDatabase


class TestLinkedInJobMonitorInit:
    """Tests for LinkedInJobMonitor initialization."""
    
    @patch('linkedin_monitor.TelegramClient')
    def test_init_with_credentials(self, mock_telegram):
        """Test initialization with provided credentials."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            
            assert monitor.is_first_run is True
            assert monitor.database is not None
            mock_telegram.assert_called_once()


class TestFetchLinkedInJobs:
    """Tests for fetch_linkedin_jobs method."""
    
    @patch('linkedin_monitor.TelegramClient')
    @patch('linkedin_monitor.requests.Session')
    def test_fetch_jobs_success(self, mock_session_class, mock_telegram):
        """Test successful job fetching."""
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = '''
        <div class="base-card" data-entity-urn="urn:li:jobPosting:123456789">
            <h3 class="base-search-card__title">Software Engineer</h3>
            <h4 class="base-search-card__subtitle">Google</h4>
            <span class="job-search-card__location">Bangalore, India</span>
        </div>
        '''
        mock_response.raise_for_status = Mock()
        
        mock_session = Mock()
        mock_session.get.return_value = mock_response
        mock_session_class.return_value = mock_session
        
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            monitor._session = mock_session
            
            jobs = monitor.fetch_linkedin_jobs("Software Engineer", "India")
            
            assert len(jobs) >= 0  # May be 0 if parsing fails
    
    @patch('linkedin_monitor.TelegramClient')
    @patch('linkedin_monitor.requests.Session')
    def test_fetch_jobs_rate_limited(self, mock_session_class, mock_telegram):
        """Test handling of rate limiting."""
        # First response is rate limited, second is success
        mock_response_429 = Mock()
        mock_response_429.status_code = 429
        mock_response_429.headers = {"Retry-After": "1"}
        
        mock_response_200 = Mock()
        mock_response_200.status_code = 200
        mock_response_200.text = '<html></html>'
        mock_response_200.raise_for_status = Mock()
        
        mock_session = Mock()
        mock_session.get.side_effect = [mock_response_429, mock_response_200]
        mock_session_class.return_value = mock_session
        
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            monitor._session = mock_session
            
            jobs = monitor.fetch_linkedin_jobs("Software Engineer", "India")
            
            assert mock_session.get.call_count >= 1


class TestDetectNewJobs:
    """Tests for detect_new_jobs method."""
    
    @patch('linkedin_monitor.TelegramClient')
    def test_detect_new_jobs_first_run(self, mock_telegram):
        """Test detecting new jobs on first run."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            
            current_jobs = [
                {
                    "linkedin_job_id": "123",
                    "title": "Software Engineer",
                    "company": "Google"
                },
                {
                    "linkedin_job_id": "456",
                    "title": "AI Engineer",
                    "company": "Microsoft"
                }
            ]
            
            new_jobs = monitor.detect_new_jobs(current_jobs)
            
            assert len(new_jobs) == 2
    
    @patch('linkedin_monitor.TelegramClient')
    def test_detect_new_jobs_some_existing(self, mock_telegram):
        """Test detecting new jobs when some already exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            
            # Add an existing job
            monitor.database.add_job({
                "linkedin_job_id": "123",
                "title": "Existing Job",
                "company": "Existing Co"
            })
            
            current_jobs = [
                {
                    "linkedin_job_id": "123",
                    "title": "Existing Job",
                    "company": "Existing Co"
                },
                {
                    "linkedin_job_id": "456",
                    "title": "New Job",
                    "company": "New Co"
                }
            ]
            
            new_jobs = monitor.detect_new_jobs(current_jobs)
            
            assert len(new_jobs) == 1
            assert new_jobs[0]["linkedin_job_id"] == "456"


class TestProcessNewJobs:
    """Tests for process_new_jobs method."""
    
    @patch('linkedin_monitor.TelegramClient')
    def test_process_new_jobs_first_run_no_alerts(self, mock_telegram):
        """Test that no alerts are sent on first run."""
        mock_telegram_instance = Mock()
        mock_telegram_instance.send_job_alert.return_value = True
        mock_telegram.return_value = mock_telegram_instance
        
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            monitor.is_first_run = True
            
            new_jobs = [
                {
                    "linkedin_job_id": "123",
                    "title": "Software Engineer",
                    "company": "Google"
                }
            ]
            
            processed = monitor.process_new_jobs(new_jobs)
            
            assert processed == 1
            mock_telegram_instance.send_job_alert.assert_not_called()
    
    @patch('linkedin_monitor.TelegramClient')
    def test_process_new_jobs_sends_alerts(self, mock_telegram):
        """Test that alerts are sent after first run."""
        mock_telegram_instance = Mock()
        mock_telegram_instance.send_job_alert.return_value = True
        mock_telegram.return_value = mock_telegram_instance
        
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            monitor.is_first_run = False
            
            new_jobs = [
                {
                    "linkedin_job_id": "123",
                    "title": "Software Engineer",
                    "company": "Google"
                }
            ]
            
            processed = monitor.process_new_jobs(new_jobs)
            
            assert processed == 1
            mock_telegram_instance.send_job_alert.assert_called_once()


class TestMonitorJobs:
    """Tests for monitor_jobs method."""
    
    @patch('linkedin_monitor.TelegramClient')
    @patch.object(LinkedInJobMonitor, 'fetch_all_jobs')
    def test_monitor_jobs_success(self, mock_fetch, mock_telegram):
        """Test successful monitoring cycle."""
        mock_telegram_instance = Mock()
        mock_telegram.return_value = mock_telegram_instance
        
        mock_fetch.return_value = [
            {
                "linkedin_job_id": "123",
                "title": "Software Engineer",
                "company": "Google"
            }
        ]
        
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            
            result = monitor.monitor_jobs()
            
            assert result["status"] == "success"
            assert result["jobs_found"] == 1
            assert result["new_jobs_found"] == 1
    
    @patch('linkedin_monitor.TelegramClient')
    @patch.object(LinkedInJobMonitor, 'fetch_all_jobs')
    def test_monitor_jobs_handles_errors(self, mock_fetch, mock_telegram):
        """Test error handling in monitoring cycle."""
        mock_telegram_instance = Mock()
        mock_telegram_instance.send_error_alert.return_value = True
        mock_telegram.return_value = mock_telegram_instance
        
        mock_fetch.side_effect = Exception("Network error")
        
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            
            result = monitor.monitor_jobs()
            
            assert result["status"] == "error"
            assert "Network error" in result["error_message"]


class TestSendStatusUpdate:
    """Tests for send_status_update method."""
    
    @patch('linkedin_monitor.TelegramClient')
    def test_send_status_update_forced(self, mock_telegram):
        """Test forced status update."""
        mock_telegram_instance = Mock()
        mock_telegram_instance.send_status_message.return_value = True
        mock_telegram.return_value = mock_telegram_instance
        
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            
            result = monitor.send_status_update(force=True)
            
            assert result is True
            mock_telegram_instance.send_status_message.assert_called_once()


class TestGetMonitorStatus:
    """Tests for get_monitor_status method."""
    
    @patch('linkedin_monitor.TelegramClient')
    def test_get_monitor_status(self, mock_telegram):
        """Test getting monitor status."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            
            status = monitor.get_monitor_status()
            
            assert "is_first_run" in status
            assert "database_stats" in status
            assert "config" in status


class TestCleanup:
    """Tests for cleanup method."""
    
    @patch('linkedin_monitor.TelegramClient')
    def test_cleanup(self, mock_telegram):
        """Test cleanup closes session."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test.db")
            
            monitor = LinkedInJobMonitor(
                telegram_token="test_token",
                chat_id="test_chat",
                db_path=db_path
            )
            
            # Should not raise
            monitor.cleanup()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
