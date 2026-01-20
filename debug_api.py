"""Debug script - try different search keywords"""
import requests
from bs4 import BeautifulSoup
from config import Config

# Try different keywords
keywords_to_test = [
    "SDE 1",
    "Software Engineer", 
    "SDE",
    "Software Developer",
    "Entry Level Software Engineer"
]

headers = Config.REQUEST_HEADERS

for keyword in keywords_to_test:
    url = 'https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search'
    params = {
        'keywords': keyword,
        'location': 'India', 
        'start': 0,
        'sortBy': 'DD',
        'f_TPR': 'r86400'  # 24 hours
    }
    
    response = requests.get(url, params=params, headers=headers, timeout=30)
    soup = BeautifulSoup(response.text, "lxml")
    job_cards = soup.find_all("div", class_="base-card")
    
    print(f"'{keyword}': {len(job_cards)} jobs from last 24hrs")
