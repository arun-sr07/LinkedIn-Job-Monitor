"""
LinkedIn Job Monitor Bot - Job Parser Tests

Unit tests for the job_parser module.
"""

import pytest
from bs4 import BeautifulSoup

# Import functions to test
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from job_parser import (
    extract_job_id,
    extract_job_data,
    parse_jobs_response,
    validate_job_data,
    escape_markdown_v2,
    format_job_for_telegram,
    format_status_for_telegram,
    get_jobs_hash,
    filter_jobs_by_location,
    clean_text
)


class TestExtractJobId:
    """Tests for extract_job_id function."""
    
    def test_extract_from_entity_urn(self):
        """Test extracting job ID from data-entity-urn attribute."""
        html = '<div class="base-card" data-entity-urn="urn:li:jobPosting:123456789"></div>'
        soup = BeautifulSoup(html, "lxml")
        card = soup.find("div")
        
        job_id = extract_job_id(card)
        assert job_id == "123456789"
    
    def test_extract_from_job_id_attr(self):
        """Test extracting job ID from data-job-id attribute."""
        html = '<div class="base-card" data-job-id="987654321"></div>'
        soup = BeautifulSoup(html, "lxml")
        card = soup.find("div")
        
        job_id = extract_job_id(card)
        assert job_id == "987654321"
    
    def test_extract_from_link(self):
        """Test extracting job ID from job link href."""
        html = '''
        <div class="base-card">
            <a class="base-card__full-link" href="https://www.linkedin.com/jobs/view/123456789"></a>
        </div>
        '''
        soup = BeautifulSoup(html, "lxml")
        card = soup.find("div")
        
        job_id = extract_job_id(card)
        assert job_id == "123456789"
    
    def test_returns_none_when_not_found(self):
        """Test returns None when no job ID can be extracted."""
        html = '<div class="base-card"></div>'
        soup = BeautifulSoup(html, "lxml")
        card = soup.find("div")
        
        job_id = extract_job_id(card)
        assert job_id is None


class TestExtractJobData:
    """Tests for extract_job_data function."""
    
    def test_extract_complete_job_data(self):
        """Test extracting complete job data from a card."""
        html = '''
        <div class="base-card" data-entity-urn="urn:li:jobPosting:123456789">
            <h3 class="base-search-card__title">Software Engineer 1</h3>
            <h4 class="base-search-card__subtitle">Google</h4>
            <span class="job-search-card__location">Bangalore, India</span>
            <time class="job-search-card__listdate" datetime="2024-01-15">2 days ago</time>
            <a class="base-card__full-link" href="https://www.linkedin.com/jobs/view/123456789"></a>
        </div>
        '''
        soup = BeautifulSoup(html, "lxml")
        card = soup.find("div")
        
        job_data = extract_job_data(card, "Software Engineer 1")
        
        assert job_data is not None
        assert job_data["linkedin_job_id"] == "123456789"
        assert job_data["title"] == "Software Engineer 1"
        assert job_data["company"] == "Google"
        assert job_data["location"] == "Bangalore, India"
        assert job_data["search_keyword"] == "Software Engineer 1"
    
    def test_returns_none_without_job_id(self):
        """Test returns None when job ID cannot be extracted."""
        html = '''
        <div class="base-card">
            <h3 class="base-search-card__title">Software Engineer</h3>
        </div>
        '''
        soup = BeautifulSoup(html, "lxml")
        card = soup.find("div")
        
        job_data = extract_job_data(card)
        assert job_data is None


class TestValidateJobData:
    """Tests for validate_job_data function."""
    
    def test_valid_job_data(self):
        """Test validation passes for valid job data."""
        job = {
            "linkedin_job_id": "123456789",
            "title": "Software Engineer",
            "company": "Google"
        }
        
        assert validate_job_data(job) is True
    
    def test_missing_required_fields(self):
        """Test validation fails when required fields are missing."""
        job = {
            "linkedin_job_id": "123456789",
            "title": "Software Engineer"
            # Missing 'company'
        }
        
        assert validate_job_data(job) is False
    
    def test_invalid_job_id_format(self):
        """Test validation fails for non-numeric job ID."""
        job = {
            "linkedin_job_id": "invalid-id",
            "title": "Software Engineer",
            "company": "Google"
        }
        
        assert validate_job_data(job) is False


class TestEscapeMarkdownV2:
    """Tests for escape_markdown_v2 function."""
    
    def test_escapes_special_characters(self):
        """Test that special characters are escaped."""
        text = "Hello_World! *Bold* [Link](url)"
        escaped = escape_markdown_v2(text)
        
        assert "\\_" in escaped
        assert "\\!" in escaped
        assert "\\*" in escaped
        assert "\\[" in escaped
    
    def test_handles_empty_string(self):
        """Test handles empty string."""
        assert escape_markdown_v2("") == ""
    
    def test_handles_none(self):
        """Test handles None input."""
        assert escape_markdown_v2(None) == ""


class TestFormatJobForTelegram:
    """Tests for format_job_for_telegram function."""
    
    def test_formats_job_correctly(self):
        """Test job is formatted with all fields."""
        job = {
            "linkedin_job_id": "123456789",
            "title": "Software Engineer",
            "company": "Google",
            "location": "Bangalore, India",
            "seniority_level": "Entry Level",
            "employment_type": "Full-time",
            "posted_date": "2024-01-15",
            "job_url": "https://www.linkedin.com/jobs/view/123456789"
        }
        
        message = format_job_for_telegram(job)
        
        assert "🔔" in message
        assert "Software Engineer" in message
        assert "Google" in message
        assert "Bangalore" in message
        assert "https://www.linkedin.com/jobs/view/123456789" in message


class TestFormatStatusForTelegram:
    """Tests for format_status_for_telegram function."""
    
    def test_formats_status_correctly(self):
        """Test status message is formatted correctly."""
        message = format_status_for_telegram(
            total_jobs=100,
            location="India",
            status_message="No new jobs detected",
            next_check_minutes=30
        )
        
        assert "🤖" in message
        assert "100" in message
        assert "India" in message
        assert "30 minutes" in message


class TestGetJobsHash:
    """Tests for get_jobs_hash function."""
    
    def test_same_jobs_same_hash(self):
        """Test same jobs produce same hash."""
        jobs = [
            {"linkedin_job_id": "123"},
            {"linkedin_job_id": "456"}
        ]
        
        hash1 = get_jobs_hash(jobs)
        hash2 = get_jobs_hash(jobs)
        
        assert hash1 == hash2
    
    def test_different_jobs_different_hash(self):
        """Test different jobs produce different hash."""
        jobs1 = [{"linkedin_job_id": "123"}]
        jobs2 = [{"linkedin_job_id": "456"}]
        
        hash1 = get_jobs_hash(jobs1)
        hash2 = get_jobs_hash(jobs2)
        
        assert hash1 != hash2
    
    def test_order_independent(self):
        """Test hash is order-independent (sorted)."""
        jobs1 = [
            {"linkedin_job_id": "123"},
            {"linkedin_job_id": "456"}
        ]
        jobs2 = [
            {"linkedin_job_id": "456"},
            {"linkedin_job_id": "123"}
        ]
        
        assert get_jobs_hash(jobs1) == get_jobs_hash(jobs2)


class TestFilterJobsByLocation:
    """Tests for filter_jobs_by_location function."""
    
    def test_filters_by_location(self):
        """Test jobs are filtered by location."""
        jobs = [
            {"linkedin_job_id": "1", "location": "Bangalore, India"},
            {"linkedin_job_id": "2", "location": "New York, USA"},
            {"linkedin_job_id": "3", "location": "Mumbai, India"}
        ]
        
        filtered = filter_jobs_by_location(jobs, "India")
        
        assert len(filtered) == 2
        assert all("India" in job["location"] for job in filtered)
    
    def test_case_insensitive(self):
        """Test filtering is case-insensitive."""
        jobs = [{"linkedin_job_id": "1", "location": "BANGALORE, INDIA"}]
        
        filtered = filter_jobs_by_location(jobs, "india")
        
        assert len(filtered) == 1
    
    def test_empty_location_returns_all(self):
        """Test empty location filter returns all jobs."""
        jobs = [
            {"linkedin_job_id": "1", "location": "India"},
            {"linkedin_job_id": "2", "location": "USA"}
        ]
        
        filtered = filter_jobs_by_location(jobs, "")
        
        assert len(filtered) == 2


class TestCleanText:
    """Tests for clean_text function."""
    
    def test_removes_extra_whitespace(self):
        """Test extra whitespace is removed."""
        text = "  Hello   World  "
        assert clean_text(text) == "Hello World"
    
    def test_handles_newlines(self):
        """Test newlines are converted to spaces."""
        text = "Hello\nWorld"
        assert clean_text(text) == "Hello World"
    
    def test_handles_empty(self):
        """Test empty string returns empty."""
        assert clean_text("") == ""
    
    def test_handles_none(self):
        """Test None returns empty string."""
        assert clean_text(None) == ""


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
