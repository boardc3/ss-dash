"""
Luxury Real Estate Scraper using ScraperAPI.
Pulls $3mm+ listings from Zillow and Redfin, sorted by newest.
"""
import os
import re
import json
import time
import requests
from pathlib import Path
from urllib.parse import urlencode, quote
from datetime import datetime
from dotenv import load_dotenv
from bs4 import BeautifulSoup

from database import init_database, insert_listing, get_connection

# Load environment variables
load_dotenv(Path(__file__).parent / ".env")

SCRAPER_API_KEY = os.getenv("SCRAPER_API_KEY")
SCRAPER_API_URL = "https://api.scraperapi.com/"

BASE_DIR = Path(__file__).parent

# Minimum price threshold
MIN_PRICE = 3000000

# City configurations
CITIES = {
    "orange_county": {
        "name": "Orange County",
        "state": "CA",
        "zillow_region": "orange-county-ca",
        "redfin_region": "county/332/CA/Orange-County",
    },
    "miami": {
        "name": "Miami",
        "state": "FL",
        "zillow_region": "miami-fl",
        "redfin_region": "city/11458/FL/Miami",
    },
    "los_angeles": {
        "name": "Los Angeles",
        "state": "CA",
        "zillow_region": "los-angeles-ca",
        "redfin_region": "city/11203/CA/Los-Angeles",
    },
    "palm_springs": {
        "name": "Palm Springs",
        "state": "CA",
        "zillow_region": "palm-springs-ca",
        "redfin_region": "city/14091/CA/Palm-Springs",
    },
    "nyc": {
        "name": "New York City",
        "state": "NY",
        "zillow_region": "new-york-ny",
        "redfin_region": "city/30749/NY/New-York",
    },
    "washington_dc": {
        "name": "Washington DC",
        "state": "DC",
        "zillow_region": "washington-dc",
        "redfin_region": "city/12839/DC/Washington-DC",
    },
}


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


def download_image(image_url: str, save_path: Path) -> bool:
    """Download an image through ScraperAPI."""
    try:
        response = scraper_api_get(image_url)
        if response.status_code == 200 and len(response.content) > 1000:
            save_path.parent.mkdir(parents=True, exist_ok=True)
            save_path.write_bytes(response.content)
            return True
    except Exception as e:
        print(f"    Failed to download image: {e}")
    return False


def sanitize_address(address: str) -> str:
    """Convert address to a safe folder name."""
    clean = re.sub(r'[^\w\s-]', '', address)
    clean = re.sub(r'\s+', '_', clean.strip())
    return clean.lower()[:100]


def is_duplicate(source_url: str) -> bool:
    """Check if a listing URL already exists in database."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM listings WHERE source_url = ?", (source_url,))
    result = cursor.fetchone()
    conn.close()
    return result is not None


def build_zillow_search_url(region: str) -> str:
    """Build Zillow search URL for luxury listings sorted by newest."""
    search_state = {
        "pagination": {},
        "isMapVisible": False,
        "filterState": {
            "price": {"min": MIN_PRICE},
            "sortSelection": {"value": "days"},  # Sort by newest
            "isAllHomes": {"value": True},
            "isForSaleByAgent": {"value": True},
            "isForSaleByOwner": {"value": True},
            "isNewConstruction": {"value": True},
            "isComingSoon": {"value": True},
        },
        "isListVisible": True,
    }
    
    base_url = f"https://www.zillow.com/{region}/"
    query = urlencode({"searchQueryState": json.dumps(search_state)})
    
    return f"{base_url}?{query}"


def extract_zillow_listing_data(html: str, url: str, city_config: dict) -> dict:
    """Extract comprehensive listing data from Zillow detail page."""
    soup = BeautifulSoup(html, 'html.parser')
    listing = {
        'source': 'zillow',
        'source_url': url,
        'city': city_config['name'],
        'state': city_config['state'],
    }
    
    # Try to extract from __NEXT_DATA__ JSON (most reliable)
    next_data_script = soup.find('script', id='__NEXT_DATA__')
    if next_data_script:
        try:
            next_data = json.loads(next_data_script.string)
            
            # Navigate to property data
            props = next_data.get('props', {})
            page_props = props.get('pageProps', {})
            
            # Try different paths for property data
            property_data = None
            if 'initialData' in page_props:
                initial = page_props['initialData']
                if isinstance(initial, dict):
                    property_data = initial.get('property', initial.get('homeInfo', {}))
            
            if 'componentProps' in page_props:
                comp = page_props['componentProps']
                if 'gdpClientCache' in comp:
                    cache = comp['gdpClientCache']
                    if isinstance(cache, str):
                        cache = json.loads(cache)
                    for key, val in cache.items():
                        if 'property' in val:
                            property_data = val['property']
                            break
            
            if property_data:
                # Basic info
                listing['address'] = property_data.get('streetAddress', property_data.get('address', {}).get('streetAddress', ''))
                listing['zip_code'] = property_data.get('zipcode', property_data.get('address', {}).get('zipcode', ''))
                listing['price'] = property_data.get('price', property_data.get('listPrice', 0))
                listing['bedrooms'] = property_data.get('bedrooms', property_data.get('beds', 0))
                listing['bathrooms'] = property_data.get('bathrooms', property_data.get('baths', 0))
                listing['sqft'] = property_data.get('livingArea', property_data.get('livingAreaValue', 0))
                listing['lot_size'] = property_data.get('lotSize', property_data.get('lotAreaValue', ''))
                listing['year_built'] = property_data.get('yearBuilt', 0)
                listing['property_type'] = property_data.get('homeType', property_data.get('propertyType', ''))
                listing['description'] = property_data.get('description', '')
                
                # Location
                listing['latitude'] = property_data.get('latitude', 0)
                listing['longitude'] = property_data.get('longitude', 0)
                
                # Listing details
                listing['listing_date'] = property_data.get('datePosted', property_data.get('listingDateTimeOnMarket', ''))
                listing['mls_number'] = property_data.get('mlsId', property_data.get('attributionInfo', {}).get('mlsId', ''))
                
                # Agent info
                attribution = property_data.get('attributionInfo', {})
                listing['agent_name'] = attribution.get('agentName', attribution.get('listingAgentName', ''))
                listing['agent_phone'] = attribution.get('agentPhoneNumber', attribution.get('listingAgentPhone', ''))
                listing['agent_email'] = attribution.get('agentEmail', '')
                listing['brokerage'] = attribution.get('brokerName', attribution.get('listingOfficeName', ''))
                
                # Schools
                schools = property_data.get('schools', [])
                if schools:
                    listing['schools'] = json.dumps([{
                        'name': s.get('name', ''),
                        'rating': s.get('rating', ''),
                        'level': s.get('level', ''),
                        'distance': s.get('distance', ''),
                        'type': s.get('type', '')
                    } for s in schools])
                
                # Features
                facts = property_data.get('resoFacts', {})
                features = []
                if facts:
                    if facts.get('heating'): features.append(f"Heating: {facts['heating']}")
                    if facts.get('cooling'): features.append(f"Cooling: {facts['cooling']}")
                    if facts.get('parking'): features.append(f"Parking: {facts['parking']}")
                    if facts.get('pool'): features.append("Pool")
                    if facts.get('spa'): features.append("Spa")
                    if facts.get('view'): features.append(f"View: {facts['view']}")
                listing['features'] = features
                
                # Images - check multiple possible locations
                photos = (property_data.get('responsivePhotos', []) or 
                         property_data.get('originalPhotos', []) or
                         property_data.get('photos', []) or
                         property_data.get('hugePhotos', []))
                if photos:
                    image_urls = []
                    for p in photos:
                        if not p:
                            continue
                        # Try direct URL first
                        url = p.get('url', '')
                        # If no direct URL, try mixedSources (get largest jpeg)
                        if not url and p.get('mixedSources', {}).get('jpeg'):
                            jpegs = p['mixedSources']['jpeg']
                            # Sort by width descending, get largest
                            sorted_jpegs = sorted(jpegs, key=lambda x: x.get('width', 0), reverse=True)
                            if sorted_jpegs:
                                url = sorted_jpegs[0].get('url', '')
                        if url:
                            image_urls.append(url)
                    listing['image_urls'] = image_urls
                
                # Store full raw data
                listing['raw_data'] = property_data
                
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            print(f"    Error parsing __NEXT_DATA__: {e}")
    
    # Fallback: Try JSON-LD
    if not listing.get('address'):
        json_ld = soup.find('script', type='application/ld+json')
        if json_ld:
            try:
                ld_data = json.loads(json_ld.string)
                if isinstance(ld_data, list):
                    ld_data = ld_data[0]
                
                if '@type' in ld_data and ld_data['@type'] in ['SingleFamilyResidence', 'House', 'Residence', 'Product']:
                    listing['address'] = ld_data.get('address', {}).get('streetAddress', '')
                    listing['description'] = ld_data.get('description', '')
                    
                    # Price from offers
                    offers = ld_data.get('offers', {})
                    if isinstance(offers, dict):
                        listing['price'] = offers.get('price', 0)
                        
            except (json.JSONDecodeError, KeyError):
                pass
    
    # Final fallback: scrape visible elements
    if not listing.get('address'):
        addr_elem = soup.find('h1', {'class': re.compile(r'address|title', re.I)})
        if addr_elem:
            listing['address'] = addr_elem.get_text(strip=True)
    
    return listing


def extract_listing_urls_from_zillow_search(html: str) -> list:
    """Extract listing URLs from Zillow search results."""
    urls = []
    soup = BeautifulSoup(html, 'html.parser')
    
    # Try __NEXT_DATA__ first
    next_data_script = soup.find('script', id='__NEXT_DATA__')
    if next_data_script:
        try:
            data = json.loads(next_data_script.string)
            props = data.get('props', {}).get('pageProps', {})
            
            # Look for search results
            search_results = None
            if 'searchPageState' in props:
                search_results = props['searchPageState'].get('cat1', {}).get('searchResults', {}).get('listResults', [])
            elif 'searchResults' in props:
                search_results = props['searchResults'].get('listResults', [])
            
            if search_results:
                for result in search_results:
                    detail_url = result.get('detailUrl', '')
                    if detail_url:
                        if not detail_url.startswith('http'):
                            detail_url = f"https://www.zillow.com{detail_url}"
                        urls.append(detail_url)
                        
        except (json.JSONDecodeError, KeyError):
            pass
    
    # Fallback: regex pattern
    if not urls:
        pattern = r'https://www\.zillow\.com/homedetails/[^"\'>\s]+'
        urls = list(set(re.findall(pattern, html)))
    
    return urls


def scrape_city(city_key: str, limit: int = 50) -> list:
    """Scrape listings for a single city."""
    config = CITIES[city_key]
    listings = []
    
    print(f"\n{'='*60}")
    print(f"Scraping {config['name']}, {config['state']}...")
    print(f"Min Price: ${MIN_PRICE:,}")
    print(f"Target: {limit} listings (sorted by newest)")
    print(f"{'='*60}")
    
    # Fetch Zillow search results
    search_url = build_zillow_search_url(config['zillow_region'])
    print(f"\nFetching search results...")
    print(f"URL: {search_url[:100]}...")
    
    try:
        response = scraper_api_get(search_url, render_js=True)
        print(f"Search response status: {response.status_code}")
        
        if response.status_code == 200:
            listing_urls = extract_listing_urls_from_zillow_search(response.text)
            print(f"Found {len(listing_urls)} listing URLs")
            
            collected = 0
            for i, url in enumerate(listing_urls):
                if collected >= limit:
                    break
                
                # Skip duplicates
                if is_duplicate(url):
                    print(f"  [{i+1}] SKIP (duplicate): {url[:60]}...")
                    continue
                
                print(f"  [{i+1}] Fetching: {url[:60]}...")
                
                try:
                    detail_response = scraper_api_get(url, render_js=True)
                    print(f"      Status: {detail_response.status_code}")
                    
                    if detail_response.status_code == 200:
                        listing_data = extract_zillow_listing_data(
                            detail_response.text, url, config
                        )
                        
                        # Validate we got essential data
                        if listing_data.get('address') and listing_data.get('price'):
                            print(f"      ✓ {listing_data['address']}")
                            print(f"        Price: ${listing_data['price']:,}")
                            print(f"        Beds: {listing_data.get('bedrooms', 'N/A')} | Baths: {listing_data.get('bathrooms', 'N/A')}")
                            print(f"        Agent: {listing_data.get('agent_name', 'N/A')}")
                            listings.append(listing_data)
                            collected += 1
                        else:
                            print(f"      ✗ Missing essential data")
                    
                    # Rate limiting
                    time.sleep(2)
                    
                except Exception as e:
                    print(f"      Error: {e}")
                    continue
                    
    except Exception as e:
        print(f"Search failed: {e}")
        import traceback
        traceback.print_exc()
    
    print(f"\n{'='*60}")
    print(f"Collected {len(listings)} listings for {config['name']}")
    print(f"{'='*60}")
    
    return listings


def download_listing_images(listing: dict, city_key: str) -> list:
    """Download all images for a listing."""
    local_paths = []
    
    image_urls = listing.get('image_urls', [])
    if not image_urls:
        return local_paths
    
    if isinstance(image_urls, str):
        image_urls = json.loads(image_urls)
    
    address = listing.get('address', 'unknown')
    address_folder = sanitize_address(address)
    image_dir = BASE_DIR / city_key / address_folder
    
    print(f"    Downloading {len(image_urls)} images to {image_dir}...")
    
    for i, url in enumerate(image_urls[:20]):  # Limit to 20 images per listing
        if not url:
            continue
        ext = 'jpg'
        filename = f"img_{i+1:02d}.{ext}"
        save_path = image_dir / filename
        
        if download_image(url, save_path):
            local_paths.append(str(save_path.relative_to(BASE_DIR)))
        
        time.sleep(0.5)  # Rate limit image downloads
    
    print(f"    Downloaded {len(local_paths)} images")
    return local_paths


def run_full_scrape(cities: list = None, limit_per_city: int = 50):
    """Run a full scrape for all or specified cities."""
    if cities is None:
        cities = list(CITIES.keys())
    
    print(f"\n{'#'*60}")
    print(f"LUXURY REAL ESTATE SCRAPER")
    print(f"Started: {datetime.now().isoformat()}")
    print(f"Cities: {', '.join(cities)}")
    print(f"Min Price: ${MIN_PRICE:,}")
    print(f"Limit per city: {limit_per_city}")
    print(f"{'#'*60}")
    
    # Initialize database
    init_database()
    
    total_listings = 0
    
    for city_key in cities:
        listings = scrape_city(city_key, limit=limit_per_city)
        
        for listing in listings:
            # Download images
            if listing.get('image_urls'):
                local_paths = download_listing_images(listing, city_key)
                listing['local_image_paths'] = local_paths
            
            # Insert into database
            listing_id = insert_listing(listing)
            if listing_id:
                total_listings += 1
                print(f"  Saved listing #{listing_id}: {listing.get('address', 'Unknown')}")
    
    print(f"\n{'#'*60}")
    print(f"SCRAPE COMPLETE")
    print(f"Total new listings saved: {total_listings}")
    print(f"Finished: {datetime.now().isoformat()}")
    print(f"{'#'*60}")
    
    return total_listings


def test_scraper_api():
    """Test that ScraperAPI is working."""
    print("Testing ScraperAPI connection...")
    
    test_url = "https://httpbin.org/ip"
    response = scraper_api_get(test_url)
    
    if response.status_code == 200:
        print(f"✓ ScraperAPI working. Response: {response.text.strip()}")
        return True
    else:
        print(f"✗ ScraperAPI failed. Status: {response.status_code}")
        return False


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "test":
            test_scraper_api()
        elif sys.argv[1] == "scrape":
            # Usage: python scraper.py scrape miami 3
            city = sys.argv[2] if len(sys.argv) > 2 else None
            limit = int(sys.argv[3]) if len(sys.argv) > 3 else 50
            
            cities = [city] if city else None
            run_full_scrape(cities=cities, limit_per_city=limit)
    else:
        run_full_scrape()
