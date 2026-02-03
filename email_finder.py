"""
Agent Email Finder v3
Directly constructs agent profile URLs on brokerage sites and extracts emails.
"""
import os
import re
import json
import time
import sqlite3
import requests
from pathlib import Path
from urllib.parse import quote_plus
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

SCRAPER_API_KEY = os.getenv("SCRAPER_API_KEY")
SCRAPER_API_URL = "https://api.scraperapi.com/"
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "listings.db"


def scraper_api_get(url: str, render_js: bool = False) -> requests.Response:
    """Make a request through ScraperAPI."""
    params = {
        "api_key": SCRAPER_API_KEY,
        "url": url,
    }
    if render_js:
        params["render"] = "true"
    
    response = requests.get(SCRAPER_API_URL, params=params, timeout=120)
    return response


def extract_emails_from_text(text: str) -> list:
    """Extract email addresses from text."""
    email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    emails = re.findall(email_pattern, text)
    # Filter out common non-agent emails
    filtered = [e for e in emails if not any(x in e.lower() for x in [
        'support', 'info@', 'noreply', 'admin', 'webmaster', 'help@', 
        'contact@', 'sales@', 'privacy', 'legal', 'press@', 'media@',
        'careers', 'jobs@', 'feedback', 'example.com', 'test@', 'no-reply'
    ])]
    return list(set(filtered))


def name_to_slug(name: str) -> str:
    """Convert agent name to URL slug format."""
    # Remove titles and suffixes
    name = re.sub(r'\b(jr|sr|ii|iii|iv|esq|ph\.?d|m\.?d)\b', '', name, flags=re.IGNORECASE)
    # Convert to lowercase, replace spaces with hyphens
    slug = name.lower().strip()
    slug = re.sub(r'[^a-z\s-]', '', slug)
    slug = re.sub(r'\s+', '-', slug)
    slug = re.sub(r'-+', '-', slug)
    return slug.strip('-')


def name_matches_email(name: str, email: str) -> bool:
    """Check if an agent name likely matches an email address."""
    name_parts = [p for p in name.lower().split() if len(p) > 1]
    email_local = email.lower().split('@')[0]
    
    # Check if any name part appears in email
    for part in name_parts:
        if len(part) > 2 and part in email_local:
            return True
    
    # Check common patterns: jsmith, j.smith, john.smith
    if len(name_parts) >= 2:
        first = name_parts[0]
        last = name_parts[-1]
        patterns = [
            f"{first[0]}{last}",      # jsmith
            f"{first[0]}.{last}",     # j.smith  
            f"{first}.{last}",        # john.smith
            f"{first}{last[0]}",      # johns
            f"{last}.{first}",        # smith.john
            f"{last}{first[0]}",      # smithj
        ]
        for pattern in patterns:
            if pattern.replace('.', '') in email_local.replace('.', ''):
                return True
    
    return False


def get_corcoran_email(agent_name: str, is_corcoran_agent: bool = False) -> dict:
    """Get email from Corcoran."""
    slug = name_to_slug(agent_name)
    
    # Try direct profile variations
    urls = [
        f"https://www.corcoran.com/real-estate-agents/{slug}",
        f"https://www.corcoran.com/agents/{slug}",
    ]
    
    print(f"    Trying Corcoran: {slug}")
    
    for url in urls:
        try:
            response = scraper_api_get(url, render_js=True)
            if response.status_code == 200 and agent_name.split()[0].lower() in response.text.lower():
                emails = extract_emails_from_text(response.text)
                for email in emails:
                    if 'corcoran.com' in email.lower():
                        print(f"      ✓ Found: {email}")
                        return {'email': email, 'source': 'corcoran'}
        except:
            pass
    
    # Only construct email if we KNOW they're at Corcoran
    if is_corcoran_agent:
        name_parts = [p.lower() for p in agent_name.split() if len(p) > 1]
        if len(name_parts) >= 2:
            first_name = name_parts[0]
            last_name = name_parts[-1]
            # Remove common suffixes
            for suffix in ['jr', 'sr', 'ii', 'iii', 'iv']:
                if last_name == suffix and len(name_parts) > 2:
                    last_name = name_parts[-2]
                    break
            likely_email = f"{first_name}.{last_name}@corcoran.com"
            print(f"      → Constructed: {likely_email}")
            return {'email': likely_email, 'source': 'corcoran_constructed'}
    
    return {}


def get_compass_email(agent_name: str) -> dict:
    """Get email from Compass agent profile."""
    slug = name_to_slug(agent_name)
    url = f"https://www.compass.com/agents/{slug}/"
    
    print(f"    Trying Compass: {slug}")
    response = scraper_api_get(url, render_js=True)
    
    if response.status_code != 200:
        return {}
    
    # Check agent name appears on page
    if agent_name.split()[0].lower() not in response.text.lower():
        return {}
    
    emails = extract_emails_from_text(response.text)
    
    for email in emails:
        if 'compass.com' in email.lower() and name_matches_email(agent_name, email):
            print(f"      ✓ Found: {email}")
            return {'email': email, 'source': 'compass'}
    
    for email in emails:
        if 'compass.com' in email.lower():
            print(f"      ✓ Found: {email}")
            return {'email': email, 'source': 'compass'}
    
    return {}


def get_douglas_elliman_email(agent_name: str) -> dict:
    """Get email from Douglas Elliman agent profile."""
    slug = name_to_slug(agent_name)
    
    # Try multiple URL formats
    urls = [
        f"https://www.elliman.com/real-estate-agents/{slug}",
        f"https://www.elliman.com/agent/{slug}",
    ]
    
    for url in urls:
        print(f"    Trying Elliman: {slug}")
        response = scraper_api_get(url, render_js=True)
        
        if response.status_code != 200:
            continue
        
        if agent_name.split()[0].lower() not in response.text.lower():
            continue
        
        emails = extract_emails_from_text(response.text)
        
        for email in emails:
            if 'elliman.com' in email.lower() and name_matches_email(agent_name, email):
                print(f"      ✓ Found: {email}")
                return {'email': email, 'source': 'douglas_elliman'}
        
        for email in emails:
            if 'elliman.com' in email.lower():
                print(f"      ✓ Found: {email}")
                return {'email': email, 'source': 'douglas_elliman'}
    
    return {}


def get_coldwell_banker_email(agent_name: str) -> dict:
    """Get email from Coldwell Banker agent search."""
    # Coldwell Banker uses search, not direct profile URLs
    search_url = f"https://www.coldwellbanker.com/search?q={quote_plus(agent_name)}&type=agent"
    
    print(f"    Trying Coldwell Banker search")
    response = scraper_api_get(search_url, render_js=True)
    
    if response.status_code != 200:
        return {}
    
    if agent_name.split()[0].lower() not in response.text.lower():
        return {}
    
    emails = extract_emails_from_text(response.text)
    
    for email in emails:
        if name_matches_email(agent_name, email):
            print(f"      ✓ Found: {email}")
            return {'email': email, 'source': 'coldwell_banker'}
    
    return {}


def get_sothebys_email(agent_name: str) -> dict:
    """Get email from Sotheby's agent profile."""
    slug = name_to_slug(agent_name)
    
    # Try search page
    search_url = f"https://www.sothebysrealty.com/eng/search?q={quote_plus(agent_name)}&type=associates"
    
    print(f"    Trying Sotheby's: {agent_name}")
    response = scraper_api_get(search_url, render_js=True)
    
    if response.status_code != 200:
        return {}
    
    if agent_name.split()[0].lower() not in response.text.lower():
        return {}
    
    emails = extract_emails_from_text(response.text)
    
    for email in emails:
        if name_matches_email(agent_name, email):
            print(f"      ✓ Found: {email}")
            return {'email': email, 'source': 'sothebys'}
    
    return {}


def get_berkshire_email(agent_name: str) -> dict:
    """Get email from Berkshire Hathaway."""
    slug = name_to_slug(agent_name)
    
    search_url = f"https://www.bhhscalifornia.com/roster/search?search={quote_plus(agent_name)}"
    
    print(f"    Trying BHHS California")
    response = scraper_api_get(search_url, render_js=True)
    
    if response.status_code != 200:
        return {}
    
    if agent_name.split()[0].lower() not in response.text.lower():
        return {}
    
    emails = extract_emails_from_text(response.text)
    
    for email in emails:
        if name_matches_email(agent_name, email):
            print(f"      ✓ Found: {email}")
            return {'email': email, 'source': 'bhhs'}
    
    return {}


def get_the_agency_email(agent_name: str) -> dict:
    """Get email from The Agency."""
    slug = name_to_slug(agent_name)
    url = f"https://www.theagencyre.com/agent/{slug}/"
    
    print(f"    Trying The Agency: {slug}")
    response = scraper_api_get(url, render_js=True)
    
    if response.status_code != 200:
        return {}
    
    if agent_name.split()[0].lower() not in response.text.lower():
        return {}
    
    emails = extract_emails_from_text(response.text)
    
    for email in emails:
        if name_matches_email(agent_name, email):
            print(f"      ✓ Found: {email}")
            return {'email': email, 'source': 'the_agency'}
    
    return {}


def get_exp_realty_email(agent_name: str) -> dict:
    """Get email from eXp Realty."""
    search_url = f"https://www.exprealty.com/agents/?search={quote_plus(agent_name)}"
    
    print(f"    Trying eXp Realty")
    response = scraper_api_get(search_url, render_js=True)
    
    if response.status_code != 200:
        return {}
    
    if agent_name.split()[0].lower() not in response.text.lower():
        return {}
    
    emails = extract_emails_from_text(response.text)
    
    for email in emails:
        if name_matches_email(agent_name, email):
            print(f"      ✓ Found: {email}")
            return {'email': email, 'source': 'exp_realty'}
    
    return {}


def find_agent_email(agent_name: str, brokerage: str = None) -> dict:
    """Find agent email based on their brokerage."""
    if not agent_name:
        return {}
    
    brokerage_lower = (brokerage or '').lower()
    
    # Try brokerage-specific lookup first
    if 'corcoran' in brokerage_lower:
        result = get_corcoran_email(agent_name, is_corcoran_agent=True)
        if result:
            return result
    
    if 'compass' in brokerage_lower:
        result = get_compass_email(agent_name)
        if result:
            return result
    
    if 'elliman' in brokerage_lower or 'douglas' in brokerage_lower:
        result = get_douglas_elliman_email(agent_name)
        if result:
            return result
    
    if 'coldwell' in brokerage_lower:
        result = get_coldwell_banker_email(agent_name)
        if result:
            return result
    
    if 'sotheby' in brokerage_lower:
        result = get_sothebys_email(agent_name)
        if result:
            return result
    
    if 'berkshire' in brokerage_lower or 'bhhs' in brokerage_lower:
        result = get_berkshire_email(agent_name)
        if result:
            return result
    
    if 'agency' in brokerage_lower and 'the' in brokerage_lower:
        result = get_the_agency_email(agent_name)
        if result:
            return result
    
    if 'exp' in brokerage_lower:
        result = get_exp_realty_email(agent_name)
        if result:
            return result
    
    # Fallback: try Compass (many agents cross-list)
    result = get_compass_email(agent_name)
    if result:
        return result
    
    return {}


def update_agent_email(listing_id: int, email: str):
    """Update the agent email in the database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE listings SET agent_email = ? WHERE id = ?", (email, listing_id))
    conn.commit()
    conn.close()


def run_email_finder(limit: int = None):
    """Find emails for all agents without emails."""
    print("\n" + "#" * 60)
    print("AGENT EMAIL FINDER v3 - Direct Profile Lookup")
    print("#" * 60)
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get listings without agent emails
    query = """
        SELECT id, agent_name, brokerage, city, state 
        FROM listings 
        WHERE agent_name IS NOT NULL 
        AND agent_name != '' 
        AND agent_name != 'None'
        AND (agent_email IS NULL OR agent_email = '')
        ORDER BY id
    """
    if limit:
        query = query.replace("ORDER BY id", f"ORDER BY id LIMIT {limit}")
    
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()
    
    print(f"Found {len(rows)} agents without emails\n")
    
    found_count = 0
    
    for i, row in enumerate(rows):
        print(f"\n[{i+1}/{len(rows)}] {row['agent_name']} @ {row['brokerage'] or 'Unknown'}")
        
        result = find_agent_email(row['agent_name'], row['brokerage'])
        
        if result and result.get('email'):
            update_agent_email(row['id'], result['email'])
            found_count += 1
            print(f"  → Saved to listing #{row['id']}")
        else:
            print(f"  ✗ No email found")
        
        time.sleep(2)  # Rate limiting
    
    print(f"\n" + "#" * 60)
    print(f"COMPLETE: Found {found_count}/{len(rows)} emails")
    print("#" * 60)


if __name__ == "__main__":
    import sys
    limit = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else None
    run_email_finder(limit)
