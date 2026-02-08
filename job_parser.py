"""
LinkedIn Job Monitor Bot - Job Parser Module

This module handles parsing and extracting job data from LinkedIn's
API responses and HTML content.
"""

import re
import logging
import hashlib
from datetime import datetime
from typing import Dict, Any, List, Optional
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def extract_job_id(job_card: BeautifulSoup) -> Optional[str]:
    """
    Extract the LinkedIn job ID from a job card element.
    
    Args:
        job_card: BeautifulSoup element representing a job card.
    
    Returns:
        The job ID string or None if not found.
    """
    # Try to get from data-entity-urn attribute
    entity_urn = job_card.get("data-entity-urn", "")
    if entity_urn:
        # Format: urn:li:jobPosting:123456789
        match = re.search(r"jobPosting:(\d+)", entity_urn)
        if match:
            return match.group(1)
    
    # Try to get from job link
    job_link = job_card.find("a", class_="base-card__full-link")
    if job_link and job_link.get("href"):
        href = job_link.get("href", "")
        match = re.search(r"/jobs/view/(\d+)", href)
        if match:
            return match.group(1)
    
    # Try data-job-id attribute
    job_id = job_card.get("data-job-id")
    if job_id:
        return str(job_id)
    
    return None


def extract_job_data(job_card: BeautifulSoup, search_keyword: str = "") -> Optional[Dict[str, Any]]:
    """
    Extract job data from a LinkedIn job card HTML element.
    
    Args:
        job_card: BeautifulSoup element representing a job card.
        search_keyword: The keyword used to find this job.
    
    Returns:
        Dictionary containing job data or None if extraction fails.
    """
    try:
        job_id = extract_job_id(job_card)
        if not job_id:
            logger.debug("Could not extract job ID from card")
            return None
        
        # Extract job title
        title_elem = job_card.find("h3", class_="base-search-card__title")
        if not title_elem:
            title_elem = job_card.find("span", class_="sr-only")
        title = title_elem.get_text(strip=True) if title_elem else "Unknown Title"
        
        # Extract company name
        company_elem = job_card.find("h4", class_="base-search-card__subtitle")
        if not company_elem:
            company_elem = job_card.find("a", class_="hidden-nested-link")
        company = company_elem.get_text(strip=True) if company_elem else "Unknown Company"
        
        # Extract location
        location_elem = job_card.find("span", class_="job-search-card__location")
        location = location_elem.get_text(strip=True) if location_elem else "Unknown Location"
        
        # Extract posted date and "X hours/days ago" text
        time_elem = job_card.find("time", class_="job-search-card__listdate")
        if not time_elem:
            time_elem = job_card.find("time", class_="job-search-card__listdate--new")
        
        posted_date = ""
        posted_ago = "Recently"
        if time_elem:
            posted_date = time_elem.get("datetime", "")
            posted_ago = time_elem.get_text(strip=True) or "Recently"  # e.g., "2 hours ago"
        
        # Detect Easy Apply - check multiple indicators
        is_easy_apply = False
        
        # Check for Easy Apply button with aria-label
        easy_apply_button = job_card.find("button", class_=lambda x: x and "jobs-apply-button" in str(x))
        if easy_apply_button:
            aria_label = easy_apply_button.get("aria-label", "").lower()
            if "easy apply" in aria_label:
                is_easy_apply = True
        
        # Check for common Easy Apply CSS classes
        if not is_easy_apply:
            easy_apply_classes = [
                "job-search-card__easy-apply-label",
                "easy-apply-badge",
                "jobs-apply-button--easy-apply",
                "artdeco-button__text"  # LinkedIn's button text class
            ]
            for class_name in easy_apply_classes:
                elem = job_card.find(class_=lambda x: x and class_name in str(x))
                if elem:
                    # For artdeco-button__text, check if it contains "Easy Apply"
                    if class_name == "artdeco-button__text":
                        if "easy apply" in elem.get_text().lower():
                            is_easy_apply = True
                            break
                    else:
                        is_easy_apply = True
                        break
        
        # Also check card text for "Easy Apply" mentions
        if not is_easy_apply:
            card_text = job_card.get_text().lower()
            if "easy apply" in card_text or "easyapply" in card_text or "linkedin easy" in card_text:
                is_easy_apply = True
        
        # Extract job URL
        link_elem = job_card.find("a", class_="base-card__full-link")
        job_url = ""
        if link_elem and link_elem.get("href"):
            job_url = link_elem.get("href", "").split("?")[0]  # Remove query params
        else:
            job_url = f"https://www.linkedin.com/jobs/view/{job_id}"
        
        # Extract metadata (seniority, employment type) if available
        metadata = extract_job_metadata(job_card)
        
        job_data = {
            "linkedin_job_id": job_id,
            "title": clean_text(title),
            "company": clean_text(company),
            "location": clean_text(location),
            "seniority_level": metadata.get("seniority_level", "Not Specified"),
            "employment_type": metadata.get("employment_type", "Not Specified"),
            "job_url": job_url,
            "description": "",  # Description requires additional API call
            "posted_date": posted_date,
            "posted_ago": posted_ago,  # Human readable "2 hours ago"
            "is_easy_apply": is_easy_apply,
            "search_keyword": search_keyword
        }
        
        return job_data
    
    except Exception as e:
        logger.error(f"Error extracting job data: {e}")
        return None


def extract_job_metadata(job_card: BeautifulSoup) -> Dict[str, str]:
    """
    Extract job metadata like seniority level and employment type.
    
    Args:
        job_card: BeautifulSoup element representing a job card.
    
    Returns:
        Dictionary with seniority_level and employment_type.
    """
    metadata = {
        "seniority_level": "Not Specified",
        "employment_type": "Not Specified"
    }
    
    # Try to find metadata in various possible locations
    metadata_items = job_card.find_all("span", class_="job-search-card__metadata-item")
    
    for item in metadata_items:
        text = item.get_text(strip=True).lower()
        if any(word in text for word in ["entry", "junior", "mid", "senior", "director", "executive"]):
            metadata["seniority_level"] = item.get_text(strip=True)
        elif any(word in text for word in ["full-time", "part-time", "contract", "temporary", "internship"]):
            metadata["employment_type"] = item.get_text(strip=True)
    
    # Also check for badges or labels
    badges = job_card.find_all("li", class_="job-result-card__metadata-item")
    for badge in badges:
        text = badge.get_text(strip=True)
        if text:
            if "time" in text.lower() or "contract" in text.lower():
                metadata["employment_type"] = text
    
    return metadata


def clean_text(text: str) -> str:
    """
    Clean and normalize text by removing extra whitespace.
    
    Args:
        text: Raw text string.
    
    Returns:
        Cleaned text string.
    """
    if not text:
        return ""
    # Remove extra whitespace and newlines
    return " ".join(text.split())


def parse_jobs_response(html_content: str, search_keyword: str = "") -> List[Dict[str, Any]]:
    """
    Parse the HTML response from LinkedIn jobs API.
    
    Args:
        html_content: Raw HTML string from the API.
        search_keyword: The keyword used in this search.
    
    Returns:
        List of parsed job dictionaries.
    """
    jobs = []
    
    try:
        soup = BeautifulSoup(html_content, "lxml")
        
        # Find all job cards
        job_cards = soup.find_all("div", class_="base-card")
        if not job_cards:
            job_cards = soup.find_all("li", class_="jobs-search-results__list-item")
        if not job_cards:
            job_cards = soup.find_all("div", class_="job-search-card")
        
        logger.debug(f"Found {len(job_cards)} job cards in response")
        
        for card in job_cards:
            job_data = extract_job_data(card, search_keyword)
            if job_data and job_data.get("linkedin_job_id"):
                jobs.append(job_data)
        
        logger.info(f"Successfully parsed {len(jobs)} jobs from response")
        
    except Exception as e:
        logger.error(f"Error parsing jobs response: {e}")
    
    return jobs


def validate_job_data(job: Dict[str, Any]) -> bool:
    """
    Validate that a job dictionary has all required fields.
    
    Args:
        job: Job data dictionary.
    
    Returns:
        True if job data is valid, False otherwise.
    """
    required_fields = ["linkedin_job_id", "title", "company"]
    
    for field in required_fields:
        if not job.get(field):
            logger.debug(f"Job missing required field: {field}")
            return False
    
    # Validate job ID format (should be numeric)
    job_id = job.get("linkedin_job_id", "")
    if not job_id.isdigit():
        logger.debug(f"Invalid job ID format: {job_id}")
        return False
    
    return True


def escape_markdown_v2(text: str) -> str:
    """
    Escape special characters for Telegram MarkdownV2 format.
    
    Args:
        text: Raw text to escape.
    
    Returns:
        Escaped text safe for MarkdownV2.
    """
    if not text:
        return ""
    
    # Characters that need escaping in MarkdownV2
    special_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    
    for char in special_chars:
        text = text.replace(char, f"\\{char}")
    
    return text


def format_job_for_telegram(job: Dict[str, Any], next_check_minutes: int = 30) -> str:
    """
    Format job data into a rich Telegram message.
    
    Args:
        job: Job data dictionary.
        next_check_minutes: Minutes until next check.
    
    Returns:
        Formatted message string with Telegram MarkdownV2 formatting.
    """
    # Escape all text fields for MarkdownV2
    title = escape_markdown_v2(job.get("title", "Unknown"))
    company = escape_markdown_v2(job.get("company", "Unknown"))
    location = escape_markdown_v2(job.get("location", "Unknown"))
    seniority = escape_markdown_v2(job.get("seniority_level", "Not Specified"))
    employment_type = escape_markdown_v2(job.get("employment_type", "Not Specified"))
    
    # Get "posted ago" text (e.g., "2 hours ago")
    posted_ago = escape_markdown_v2(job.get("posted_ago", "Recently"))
    
    # Check if this is a priority company
    is_priority = job.get("_is_priority", False)
    priority_badge = "⭐ *TOP COMPANY* ⭐\n\n" if is_priority else ""
    
    # Job URL doesn't need full escaping, just parentheses
    job_url = job.get("job_url", "")
    if not job_url:
        job_url = f"https://www.linkedin.com/jobs/view/{job.get('linkedin_job_id', '')}"
    
    # Calculate next check time
    next_check_time = datetime.now()
    from datetime import timedelta
    next_check_time = next_check_time + timedelta(minutes=next_check_minutes)
    next_check_str = escape_markdown_v2(next_check_time.strftime("%I:%M %p"))
    
    message = f"""🔔 *New Job Alert\\!*

{priority_badge}💼 *Position*: {title}
🏢 *Company*: {company}
📍 *Location*: {location}
📊 *Level*: {seniority}
📋 *Type*: {employment_type}

⏱️ *Posted*: {posted_ago}

🔗 [Apply on LinkedIn]({job_url})

⏰ *Next check*: {next_check_str} \\(in {next_check_minutes} min\\)"""
    
    return message


def format_status_for_telegram(
    total_jobs: int,
    location: str,
    status_message: str = "No new jobs detected",
    next_check_minutes: int = 30
) -> str:
    """
    Format status update message for Telegram.
    
    Args:
        total_jobs: Total number of jobs tracked.
        location: Monitored location.
        status_message: Current status description.
        next_check_minutes: Minutes until next check.
    
    Returns:
        Formatted status message string.
    """
    check_time = datetime.now().strftime("%B %d, %Y at %I:%M %p")
    check_time = escape_markdown_v2(check_time)
    location = escape_markdown_v2(location)
    status_message = escape_markdown_v2(status_message)
    
    message = f"""🤖 *LinkedIn Job Monitor Status*

✅ Script is running normally
🔍 Continuously monitoring for new jobs
📊 Keywords: Software Engineer 1, AI Engineer 1, SDE 1, ML Engineer 1
📍 Location: {location}

🕐 Status check: {check_time}
⏰ Next check in: {next_check_minutes} minutes
📋 Total jobs tracked: {total_jobs}

Current status: {status_message}"""
    
    return message


def get_jobs_hash(jobs: List[Dict[str, Any]]) -> str:
    """
    Generate a hash representing the current state of jobs.
    
    This is used for change detection between polling cycles.
    
    Args:
        jobs: List of job dictionaries.
    
    Returns:
        MD5 hash string of job IDs.
    """
    job_ids = sorted([job.get("linkedin_job_id", "") for job in jobs])
    combined = ",".join(job_ids)
    return hashlib.md5(combined.encode()).hexdigest()


def filter_jobs_by_location(jobs: List[Dict[str, Any]], location: str) -> List[Dict[str, Any]]:
    """
    Filter jobs to only include those matching the specified location.
    
    Args:
        jobs: List of job dictionaries.
        location: Location string to filter by (case-insensitive).
    
    Returns:
        Filtered list of jobs.
    """
    if not location:
        return jobs
    
    location_lower = location.lower()
    filtered = []
    
    for job in jobs:
        job_location = job.get("location", "").lower()
        if location_lower in job_location:
            filtered.append(job)
    
    return filtered


def filter_jobs_by_excluded_keywords(jobs: List[Dict[str, Any]], excluded_keywords: List[str]) -> List[Dict[str, Any]]:
    """
    Filter out jobs that contain excluded keywords in the title.
    
    Args:
        jobs: List of job dictionaries.
        excluded_keywords: List of keywords to exclude (case-insensitive).
    
    Returns:
        Filtered list excluding jobs with those keywords in title.
    """
    if not excluded_keywords:
        return jobs
    
    # Convert to lowercase for case-insensitive matching
    excluded_lower = [kw.lower() for kw in excluded_keywords]
    filtered = []
    
    for job in jobs:
        title = job.get("title", "").lower()
        
        # Check if any excluded keyword is in the title
        should_exclude = False
        for keyword in excluded_lower:
            if keyword in title:
                logger.debug(f"❌ Excluded (contains '{keyword}'): {job.get('title')}")
                should_exclude = True
                break
        
        if not should_exclude:
            filtered.append(job)
    
    logger.info(f"After excluding senior/lead roles: {len(filtered)} jobs (removed {len(jobs) - len(filtered)})")
    return filtered


def filter_easy_apply_jobs(jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Filter out Easy Apply jobs.
    
    Args:
        jobs: List of job dictionaries.
    
    Returns:
        Filtered list excluding Easy Apply jobs.
    """
    filtered = []
    easy_apply_count = 0
    
    for job in jobs:
        if job.get("is_easy_apply", False):
            easy_apply_count += 1
            logger.debug(f"❌ Skipped Easy Apply: {job.get('title')} at {job.get('company')}")
        else:
            filtered.append(job)
    
    if easy_apply_count > 0:
        logger.info(f"Filtered out {easy_apply_count} Easy Apply jobs, {len(filtered)} remaining")
    
    return filtered


def filter_jobs_by_excluded_companies(jobs: List[Dict[str, Any]], excluded_companies: List[str]) -> List[Dict[str, Any]]:
    """
    Filter out jobs from excluded companies.
    
    Args:
        jobs: List of job dictionaries.
        excluded_companies: List of company names to exclude (case-insensitive partial match).
    
    Returns:
        Filtered list excluding jobs from those companies.
    """
    if not excluded_companies:
        return jobs
    
    # Convert to lowercase for case-insensitive matching
    excluded_lower = [c.lower() for c in excluded_companies]
    filtered = []
    excluded_count = 0
    
    for job in jobs:
        company = job.get("company", "").lower()
        
        # Check if any excluded company matches
        should_exclude = False
        for excluded in excluded_lower:
            if excluded in company or company in excluded:
                should_exclude = True
                logger.debug(f"❌ Excluded company: {job.get('company')} - {job.get('title')}")
                excluded_count += 1
                break
        
        if not should_exclude:
            filtered.append(job)
    
    if excluded_count > 0:
        logger.info(f"Filtered out {excluded_count} jobs from excluded companies, {len(filtered)} remaining")
    
    return filtered


def filter_jobs_by_company(jobs: List[Dict[str, Any]], target_companies: List[str]) -> List[Dict[str, Any]]:
    """
    Filter jobs to only include those from target companies.
    
    Args:
        jobs: List of job dictionaries.
        target_companies: List of company names to filter by (case-insensitive partial match).
    
    Returns:
        Filtered list of jobs from target companies only.
    """
    if not target_companies:
        return jobs
    
    # Convert target companies to lowercase for case-insensitive matching
    target_companies_lower = [c.lower() for c in target_companies]
    filtered = []
    
    for job in jobs:
        company = job.get("company", "").lower()
        
        # Check if any target company is in the job's company name
        for target in target_companies_lower:
            if target in company or company in target:
                filtered.append(job)
                logger.info(f"✅ Big company match: {job.get('company')} - {job.get('title')}")
                break
    
    return filtered


def prioritize_jobs_by_company(jobs: List[Dict[str, Any]], priority_companies: List[str]) -> List[Dict[str, Any]]:
    """
    Sort jobs so that priority companies appear first.
    
    All jobs are returned, but jobs from priority companies are placed at the front
    of the list so they get alerted first.
    
    Args:
        jobs: List of job dictionaries.
        priority_companies: List of company names to prioritize (case-insensitive partial match).
    
    Returns:
        Sorted list with priority company jobs first, then other jobs.
    """
    if not priority_companies or not jobs:
        return jobs
    
    # Convert priority companies to lowercase for case-insensitive matching
    priority_companies_lower = [c.lower() for c in priority_companies]
    
    priority_jobs = []
    other_jobs = []
    
    for job in jobs:
        company = job.get("company", "").lower()
        is_priority = False
        
        # Check if any priority company matches
        for target in priority_companies_lower:
            if target in company or company in target:
                is_priority = True
                job["_is_priority"] = True  # Mark for logging/display
                logger.info(f"⭐ Priority company: {job.get('company')} - {job.get('title')}")
                break
        
        if is_priority:
            priority_jobs.append(job)
        else:
            other_jobs.append(job)
    
    # Return priority jobs first, then the rest
    logger.info(f"Jobs sorted: {len(priority_jobs)} priority, {len(other_jobs)} other")
    return priority_jobs + other_jobs


def extract_experience_years(text: str) -> Optional[int]:
    """
    Extract minimum years of experience required from job description text.
    
    Looks for patterns like:
    - "2+ years", "3-5 years", "minimum 2 years"
    - "2 years of experience", "two years experience"
    - "entry level", "fresher", "0-1 years" (returns 0)
    
    Args:
        text: Job description text.
    
    Returns:
        Minimum years of experience required, or None if not found.
    """
    if not text:
        return None
    
    text_lower = text.lower()
    
    # Check for entry level / fresher first (return 0)
    entry_level_patterns = [
        r'\bentry[\s-]?level\b',
        r'\bfresher\b',
        r'\bfreshers\b',
        r'\bgraduate\b',
        r'\b0[\s-]?(?:to|\-)[\s-]?1[\s-]?year',
        r'\b0\+?\s*year',
        r'\bnew[\s-]?grad',
    ]
    
    for pattern in entry_level_patterns:
        if re.search(pattern, text_lower):
            logger.debug("Detected entry-level position")
            return 0
    
    # Patterns to extract years of experience
    experience_patterns = [
        # "2+ years", "2-3 years", "2 to 3 years"
        r'(\d+)\s*[\+\-]?\s*(?:to|\-)?\s*\d*\s*(?:years?|yrs?)(?:\s+of)?\s*(?:experience|exp)?',
        # "minimum 2 years", "at least 2 years"
        r'(?:minimum|at\s*least|min)\s*(?:of\s*)?(\d+)\s*(?:years?|yrs?)',
        # "2 years experience", "2 yrs exp"
        r'(\d+)\s*(?:years?|yrs?)\s*(?:of\s*)?(?:experience|exp|work)',
        # "experience: 2 years"
        r'experience\s*[:\-]\s*(\d+)\s*(?:years?|yrs?)',
        # "2-year experience"
        r'(\d+)[\s-]?year\s*(?:of\s*)?experience',
    ]
    
    years_found = []
    for pattern in experience_patterns:
        matches = re.findall(pattern, text_lower)
        for match in matches:
            try:
                years = int(match)
                if 0 <= years <= 20:  # Sanity check
                    years_found.append(years)
            except ValueError:
                continue
    
    if years_found:
        min_years = min(years_found)
        logger.debug(f"Experience requirement detected: {min_years} years (found: {years_found})")
        return min_years
    
    return None


def filter_jobs_by_experience(jobs: List[Dict[str, Any]], max_years: int) -> List[Dict[str, Any]]:
    """
    Filter out jobs that require more than the specified years of experience.
    
    Jobs that don't mention experience requirements are INCLUDED.
    
    Args:
        jobs: List of job dictionaries with 'description' field.
        max_years: Maximum years of experience to allow.
    
    Returns:
        Filtered list of jobs.
    """
    filtered = []
    filtered_out_count = 0
    
    for job in jobs:
        description = job.get("description", "")
        required_years = extract_experience_years(description)
        
        # Include job if:
        # - No experience requirement found (None), OR
        # - Required years <= max_years
        if required_years is None or required_years <= max_years:
            filtered.append(job)
            if required_years is not None:
                logger.debug(f"✅ Included ({required_years} years): {job.get('title')}")
        else:
            filtered_out_count += 1
            logger.info(f"❌ Filtered out ({required_years} years required): {job.get('title')} at {job.get('company')}")
    
    if filtered_out_count > 0:
        logger.info(f"Filtered out {filtered_out_count} jobs requiring >{max_years} years experience")
    
    return filtered


def parse_job_description(html_content: str) -> str:
    """
    Parse job description from LinkedIn job detail page HTML.
    
    Args:
        html_content: Raw HTML from job detail page.
    
    Returns:
        Extracted job description text.
    """
    try:
        soup = BeautifulSoup(html_content, "lxml")
        
        # Try different selectors for job description
        description_selectors = [
            ("div", {"class": "description__text"}),
            ("div", {"class": "show-more-less-html__markup"}),
            ("section", {"class": "description"}),
            ("div", {"class": "jobs-description-content__text"}),
            ("div", {"class": "jobs-box__html-content"}),
        ]
        
        for tag, attrs in description_selectors:
            desc_elem = soup.find(tag, attrs)
            if desc_elem:
                return desc_elem.get_text(separator=" ", strip=True)
        
        # Fallback: look for any element with "description" in class
        desc_elem = soup.find(class_=lambda x: x and "description" in str(x).lower())
        if desc_elem:
            return desc_elem.get_text(separator=" ", strip=True)
        
        return ""
    except Exception as e:
        logger.error(f"Error parsing job description: {e}")
        return ""
