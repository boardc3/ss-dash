"""
Enhanced Real Estate Scraper
- Schools data from Zillow
- Agent emails from brokerage websites  
- Higher quality images from brokerage sites
"""
import os
import re
import json
import time
import requests
from pathlib import Path
from urllib.parse import urlencode, urlparse
from datetime import datetime
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

SCRAPER_API_KEY = os.getenv("SCRAPER_API_KEY")
SCRAPER_API_URL = "https://api.scraperapi.com/"
BASE_DIR = Path(__file__).parent
MIN_PRICE = 3000000

CITIES = {
    "orange_county": {
        "name": "Orange County",
        "state": "CA",
        "zillow_region": "orange-county-ca",
    },
    "miami": {
        "name": "Miami",
        "state": "FL", 
        "zillow_region": "miami-fl",
    },
    "los_angeles": {
        "name": "Los Angeles",
        "state": "CA",
        "zillow_region": "los-angeles-ca",
    },
    "palm_springs": {
        "name": "Palm Springs",
        "state": "CA",
        "zillow_region": "palm-springs-ca",
    },
    "nyc": {
        "name": "New York City",
        "state": "NY",
        "zillow_region": "new-york-ny",
    },
    "newport_beach": {
        "name": "Newport Beach",
        "state": "CA",
        "zillow_region": "newport-beach-ca",
    },
    "hamptons": {
        "name": "Hamptons",
        "state": "NY",
        "zillow_region": "the-hamptons-ny",
    },
    "west_palm_beach": {
        "name": "West Palm Beach",
        "state": "FL",
        "zillow_region": "west-palm-beach-fl",
    },
}

# Brokerage URL patterns
BROKERAGE_PATTERNS = {
    "compass": {
        "search_url": "https://www.compass.com/homedetails/{address_slug}/",
        "domain": "compass.com",
    },
    "sothebys": {
        "domain": "sothebysrealty.com",
    },
    "douglaselliman": {
        "domain": "elliman.com",
    },
    "coldwellbanker": {
        "domain": "coldwellbanker.com",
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


def get_schools_from_greatschools(lat: float, lon: float, city: str, state: str) -> list:
    """Fetch schools from GreatSchools by coordinates as fallback."""
    try:
        state_lower = state.lower()
        city_slug = city.lower().replace(' ', '-')
        
        gs_url = f'https://www.greatschools.org/{state_lower}/{city_slug}/schools/?lat={lat}&lon={lon}&distance=5'
        
        print(f"      Trying GreatSchools ({city_slug})...")
        response = scraper_api_get(gs_url, render_js=True)
        if response.status_code != 200:
            return []
        
        text = response.text
        schools = []
        seen_names = set()
        
        # Find school names that look like actual schools
        school_pattern = r'"name":"((?:[^"]*(?:School|Academy|Elementary|High|Middle|Preparatory)[^"]*))"'
        
        for match in re.finditer(school_pattern, text):
            name = match.group(1)
            if name in seen_names or len(name) < 5:
                continue
            
            # Get larger context to find rating (rating can be 500+ chars away from name)
            start = max(0, match.start() - 500)
            end = min(len(text), match.end() + 1500)
            context = text[start:end]
            
            # Look for rating in context - pattern: "rating":N
            rating_match = re.search(r'"rating":(\d+)', context)
            rating = int(rating_match.group(1)) if rating_match else None
            
            # Look for grade range
            grades_match = re.search(r'"gradeRange":"([^"]+)"', context)
            grades = grades_match.group(1) if grades_match else ''
            
            # Look for school type
            type_match = re.search(r'"schoolType":"([^"]+)"', context)
            school_type = type_match.group(1).title() if type_match else 'Public'
            
            # Look for distance
            dist_match = re.search(r'"distance":([\d.]+)', context)
            distance = f"{float(dist_match.group(1)):.1f} mi" if dist_match else ''
            
            if rating:  # Only add schools with ratings
                seen_names.add(name)
                schools.append({
                    'name': name,
                    'rating': rating,
                    'greatschools_rating': rating,
                    'grades': grades,
                    'level': grades,
                    'type': school_type,
                    'distance': distance,
                })
                
                if len(schools) >= 6:  # Limit to 6 schools
                    break
        
        return schools
    except Exception as e:
        print(f"      GreatSchools error: {e}")
        return []


def get_zillow_schools(zpid: int, html: str = None, lat: float = None, lon: float = None, city: str = None, state: str = None) -> list:
    """Fetch comprehensive schools data for a Zillow property.
    
    First tries to find schools in provided HTML, then GreatSchools fallback.
    """
    def find_schools_in_html(page_html):
        soup = BeautifulSoup(page_html, 'html.parser')
        
        # Try __NEXT_DATA__ script
        next_data = soup.find('script', id='__NEXT_DATA__')
        if next_data:
            try:
                data = json.loads(next_data.string)
                schools = find_schools_recursive(data)
                if schools:
                    return schools
            except:
                pass
        
        # Try other script tags that might contain school data
        for script in soup.find_all('script'):
            if script.string and 'schools' in script.string.lower():
                try:
                    text = script.string
                    json_matches = re.findall(r'\{[^{}]*"schools"\s*:\s*\[[^\]]*\][^{}]*\}', text)
                    for match in json_matches:
                        try:
                            obj = json.loads(match)
                            if 'schools' in obj and isinstance(obj['schools'], list):
                                return obj['schools']
                        except:
                            continue
                except:
                    pass
        
        return None
    
    def find_schools_recursive(obj, depth=0):
        """Recursively search for schools data in nested structure."""
        if depth > 15:
            return None
        if isinstance(obj, dict):
            for key in ['schools', 'nearbySchools', 'assignedSchools']:
                if key in obj:
                    val = obj[key]
                    if isinstance(val, list) and len(val) > 0:
                        first = val[0]
                        if isinstance(first, dict) and any(k in first for k in ['name', 'schoolName', 'rating', 'greatSchoolsRating', 'grades']):
                            return val
            for k, v in obj.items():
                result = find_schools_recursive(v, depth + 1)
                if result:
                    return result
        elif isinstance(obj, list):
            for item in obj:
                result = find_schools_recursive(item, depth + 1)
                if result:
                    return result
        return None
    
    # First try with provided HTML (Zillow data)
    if html:
        schools = find_schools_in_html(html)
        if schools:
            return [parse_school_data(s) for s in schools]
    
    # Fallback to GreatSchools if we have coordinates
    if lat and lon and city and state:
        schools = get_schools_from_greatschools(lat, lon, city, state)
        if schools:
            return schools
    
    return []


def parse_school_data(s: dict) -> dict:
    """Parse school data from Zillow into a comprehensive format."""
    return {
        'name': s.get('name', s.get('schoolName', '')),
        'rating': s.get('rating', s.get('greatSchoolsRating', s.get('gsRating', ''))),
        'greatschools_rating': s.get('greatSchoolsRating', s.get('gsRating', s.get('rating', ''))),
        'level': s.get('level', s.get('grades', s.get('gradesRange', ''))),
        'grades': s.get('grades', s.get('gradesRange', s.get('level', ''))),
        'distance': s.get('distance', s.get('distanceMiles', '')),
        'type': s.get('type', s.get('schoolType', s.get('fundingType', ''))),
        'is_assigned': s.get('isAssigned', s.get('assigned', False)),
        'student_teacher_ratio': s.get('studentTeacherRatio', s.get('studentsPerTeacher', '')),
        'total_students': s.get('totalStudents', s.get('enrollment', '')),
        'reviews_count': s.get('reviewsCount', s.get('numReviews', '')),
        'parent_rating': s.get('parentRating', s.get('communityRating', '')),
        'link': s.get('link', s.get('url', s.get('greatSchoolsLink', ''))),
    }


def find_compass_listing(address: str, city: str, state: str) -> str:
    """Find the Compass listing URL for a property."""
    # Create address slug for Compass
    address_clean = re.sub(r'[^\w\s-]', '', address)
    address_slug = address_clean.replace(' ', '-')
    city_clean = city.replace(' ', '-')
    
    # Try Compass search
    search_url = f"https://www.compass.com/homes-for-sale/{city_clean}-{state.lower()}/address={address_clean.replace(' ', '+')}"
    
    try:
        response = scraper_api_get(search_url, render_js=True)
        if response.status_code == 200:
            # Look for the listing URL in the response
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Find listing links
            for link in soup.find_all('a', href=True):
                href = link['href']
                if '/homedetails/' in href and address_slug.lower()[:20] in href.lower():
                    if not href.startswith('http'):
                        href = f"https://www.compass.com{href}"
                    return href
            
            # Try direct URL pattern
            direct_url = f"https://www.compass.com/homedetails/{address_slug}-{city_clean}-{state}/{address_slug}_pid/"
            test_response = scraper_api_get(direct_url)
            if test_response.status_code == 200 and 'Page not found' not in test_response.text:
                return direct_url
                
    except Exception as e:
        print(f"      Error finding Compass listing: {e}")
    
    return None


def find_brokerage_listing(address: str, city: str, state: str, brokerage: str) -> str:
    """Find the brokerage listing URL based on brokerage name."""
    if not brokerage:
        return None
    
    brokerage_lower = brokerage.lower()
    
    if 'compass' in brokerage_lower:
        return find_compass_listing(address, city, state)
    
    # For other brokerages, try Google search pattern
    # (could be expanded for each brokerage)
    
    return None


def scrape_compass_listing(url: str) -> dict:
    """Scrape agent email and images from Compass listing."""
    result = {'email': None, 'images': []}
    
    try:
        response = scraper_api_get(url, render_js=True)
        if response.status_code != 200:
            return result
        
        soup = BeautifulSoup(response.text, 'html.parser')
        html = response.text
        
        # Find agent email
        # Compass often has mailto: links or email patterns
        email_patterns = [
            r'mailto:([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',
            r'"email"\s*:\s*"([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})"',
            r'([a-zA-Z0-9._%+-]+@compass\.com)',
        ]
        
        for pattern in email_patterns:
            matches = re.findall(pattern, html)
            if matches:
                result['email'] = matches[0]
                break
        
        # Find high-quality images
        # Compass uses various image URL patterns
        image_patterns = [
            r'https://images\.compass\.com/[^"\'>\s]+\.(?:jpg|jpeg|png|webp)',
            r'https://[^"\'>\s]*cloudinary[^"\'>\s]*compass[^"\'>\s]*\.(?:jpg|jpeg|png|webp)',
        ]
        
        images = set()
        for pattern in image_patterns:
            matches = re.findall(pattern, html, re.IGNORECASE)
            for match in matches:
                # Filter out thumbnails, get larger versions
                if 'thumb' not in match.lower() and 'small' not in match.lower():
                    # Try to get the largest version
                    large_url = re.sub(r'/\d+x\d+/', '/2048x2048/', match)
                    large_url = re.sub(r'w_\d+', 'w_2048', large_url)
                    images.add(large_url)
        
        # Also check for image URLs in JSON data
        scripts = soup.find_all('script', type='application/json')
        for script in scripts:
            try:
                data = json.loads(script.string)
                def extract_images(obj):
                    if isinstance(obj, str) and ('compass.com' in obj or 'cloudinary' in obj):
                        if any(ext in obj.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
                            images.add(obj)
                    elif isinstance(obj, dict):
                        for v in obj.values():
                            extract_images(v)
                    elif isinstance(obj, list):
                        for item in obj:
                            extract_images(item)
                extract_images(data)
            except:
                pass
        
        result['images'] = list(images)[:30]  # Limit to 30 images
        
    except Exception as e:
        print(f"      Error scraping Compass: {e}")
    
    return result


def scrape_brokerage(url: str, brokerage: str) -> dict:
    """Scrape agent email and images from brokerage listing."""
    if not url:
        return {'email': None, 'images': []}
    
    brokerage_lower = brokerage.lower() if brokerage else ''
    
    if 'compass' in brokerage_lower or 'compass.com' in url:
        return scrape_compass_listing(url)
    
    # Generic fallback - try to find email
    result = {'email': None, 'images': []}
    try:
        response = scraper_api_get(url, render_js=True)
        if response.status_code == 200:
            # Find any email
            emails = re.findall(r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', response.text)
            # Filter out generic emails
            for email in emails:
                if not any(x in email.lower() for x in ['noreply', 'support', 'info@', 'contact@', 'admin']):
                    result['email'] = email
                    break
    except:
        pass
    
    return result


def extract_zillow_listing_data(html: str, url: str, city_config: dict) -> dict:
    """Extract comprehensive listing data from Zillow detail page."""
    soup = BeautifulSoup(html, 'html.parser')
    listing = {
        'source': 'zillow',
        'source_url': url,
        'city': city_config['name'],
        'state': city_config['state'],
    }
    
    next_data_script = soup.find('script', id='__NEXT_DATA__')
    if next_data_script:
        try:
            next_data = json.loads(next_data_script.string)
            
            # Navigate to property data
            props = next_data.get('props', {})
            page_props = props.get('pageProps', {})
            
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
                        if isinstance(val, dict) and 'property' in val:
                            property_data = val['property']
                            break
            
            if property_data:
                # Basic info
                listing['zpid'] = property_data.get('zpid')
                listing['address'] = property_data.get('streetAddress', property_data.get('address', {}).get('streetAddress', ''))
                listing['zip_code'] = property_data.get('zipcode', property_data.get('address', {}).get('zipcode', ''))
                
                # Get actual city from Zillow (for GreatSchools lookup)
                actual_city = property_data.get('city', property_data.get('address', {}).get('city', ''))
                if actual_city:
                    listing['actual_city'] = actual_city  # Store for GreatSchools lookup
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
                listing['mls_number'] = property_data.get('mlsid', property_data.get('attributionInfo', {}).get('mlsId', ''))
                
                # Agent info
                attribution = property_data.get('attributionInfo', {})
                listing['agent_name'] = attribution.get('agentName', attribution.get('listingAgentName', ''))
                listing['agent_phone'] = attribution.get('agentPhoneNumber', attribution.get('listingAgentPhone', ''))
                listing['brokerage'] = attribution.get('brokerName', attribution.get('listingOfficeName', ''))
                
                # Get broker phone if available
                listing['broker_phone'] = attribution.get('brokerPhoneNumber', '')
                
                # Schools - try to extract from various locations with comprehensive data
                schools = property_data.get('schools', [])
                if not schools:
                    schools = property_data.get('nearbySchools', [])
                if not schools:
                    schools = property_data.get('assignedSchools', [])
                if schools:
                    listing['schools'] = [parse_school_data(s) for s in schools]
                
                # Additional property details
                listing['hoa_fee'] = property_data.get('monthlyHoaFee', property_data.get('hoaFee', ''))
                listing['tax_assessed_value'] = property_data.get('taxAssessedValue', '')
                listing['annual_tax'] = property_data.get('propertyTaxRate', property_data.get('taxAnnualAmount', ''))
                listing['zestimate'] = property_data.get('zestimate', '')
                listing['rent_zestimate'] = property_data.get('rentZestimate', '')
                listing['days_on_zillow'] = property_data.get('daysOnZillow', property_data.get('timeOnZillow', ''))
                listing['views'] = property_data.get('pageViewCount', property_data.get('views', ''))
                listing['saves'] = property_data.get('favoriteCount', property_data.get('saves', ''))
                
                # Features and amenities
                home_facts = property_data.get('resoFacts', property_data.get('homeFacts', {}))
                if home_facts:
                    listing['heating'] = home_facts.get('heating', '')
                    listing['cooling'] = home_facts.get('cooling', '')
                    listing['parking'] = home_facts.get('parking', home_facts.get('parkingFeatures', ''))
                    listing['garage_spaces'] = home_facts.get('garageSpaces', '')
                    listing['stories'] = home_facts.get('stories', home_facts.get('levels', ''))
                    listing['basement'] = home_facts.get('basement', '')
                    listing['architectural_style'] = home_facts.get('architecturalStyle', '')
                    listing['construction_materials'] = home_facts.get('constructionMaterials', '')
                    listing['roof'] = home_facts.get('roofType', home_facts.get('roof', ''))
                    listing['flooring'] = home_facts.get('flooring', '')
                    listing['appliances'] = home_facts.get('appliances', '')
                    listing['laundry'] = home_facts.get('laundryFeatures', '')
                    listing['pool'] = home_facts.get('hasPool', home_facts.get('poolFeatures', ''))
                    listing['waterfront'] = home_facts.get('waterfront', home_facts.get('waterfrontFeatures', ''))
                    listing['view'] = home_facts.get('view', home_facts.get('viewType', ''))
                
                # Neighborhood info
                neighborhood_region = property_data.get('neighborhoodRegion') or {}
                listing['neighborhood'] = property_data.get('neighborhood', neighborhood_region.get('name', ''))
                listing['walk_score'] = property_data.get('walkScore', '')
                listing['transit_score'] = property_data.get('transitScore', '')
                listing['bike_score'] = property_data.get('bikeScore', '')
                
                # Images from Zillow (fallback)
                photos = (property_data.get('responsivePhotos', []) or 
                         property_data.get('originalPhotos', []) or
                         property_data.get('photos', []))
                if photos:
                    image_urls = []
                    for p in photos:
                        if not p:
                            continue
                        url_img = p.get('url', '')
                        if not url_img and p.get('mixedSources', {}).get('jpeg'):
                            jpegs = p['mixedSources']['jpeg']
                            sorted_jpegs = sorted(jpegs, key=lambda x: x.get('width', 0), reverse=True)
                            if sorted_jpegs:
                                url_img = sorted_jpegs[0].get('url', '')
                        if url_img:
                            image_urls.append(url_img)
                    listing['zillow_image_urls'] = image_urls
                
                # Store raw data
                listing['raw_data'] = property_data
                
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            print(f"      Error parsing data: {e}")
    
    return listing


def extract_listing_urls_from_zillow_search(html: str) -> list:
    """Extract listing URLs from Zillow search results."""
    urls = []
    soup = BeautifulSoup(html, 'html.parser')
    
    next_data_script = soup.find('script', id='__NEXT_DATA__')
    if next_data_script:
        try:
            data = json.loads(next_data_script.string)
            props = data.get('props', {}).get('pageProps', {})
            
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
    
    if not urls:
        pattern = r'https://www\.zillow\.com/homedetails/[^"\'>\s]+'
        urls = list(set(re.findall(pattern, html)))
    
    return urls


def download_image(image_url: str, save_path: Path) -> bool:
    """Download an image through ScraperAPI."""
    try:
        response = scraper_api_get(image_url)
        if response.status_code == 200 and len(response.content) > 1000:
            save_path.parent.mkdir(parents=True, exist_ok=True)
            save_path.write_bytes(response.content)
            return True
    except Exception as e:
        print(f"      Download failed: {e}")
    return False


def sanitize_address(address: str) -> str:
    """Convert address to a safe folder name."""
    clean = re.sub(r'[^\w\s-]', '', address)
    clean = re.sub(r'\s+', '_', clean.strip())
    return clean.lower()[:100]


def is_duplicate(source_url: str) -> bool:
    """Check if listing URL exists in database."""
    import sqlite3
    conn = sqlite3.connect(BASE_DIR / "listings.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM listings WHERE source_url = ?", (source_url,))
    result = cursor.fetchone()
    conn.close()
    return result is not None


def save_listing(listing: dict) -> int:
    """Save listing to database."""
    import sqlite3
    
    conn = sqlite3.connect(BASE_DIR / "listings.db")
    cursor = conn.cursor()
    
    # Serialize ALL JSON fields (lists and dicts)
    for field, value in list(listing.items()):
        if isinstance(value, (list, dict)):
            listing[field] = json.dumps(value)
        elif value is None:
            listing[field] = ''
        elif not isinstance(value, (str, int, float, bool)):
            listing[field] = str(value)
    
    listing['scraped_at'] = datetime.utcnow().isoformat()
    
    columns = ', '.join(listing.keys())
    placeholders = ', '.join(['?' for _ in listing])
    
    try:
        cursor.execute(
            f"INSERT OR REPLACE INTO listings ({columns}) VALUES ({placeholders})",
            list(listing.values())
        )
        conn.commit()
        listing_id = cursor.lastrowid
    except Exception as e:
        print(f"      DB Error: {e}")
        listing_id = None
    finally:
        conn.close()
    
    return listing_id


def scrape_listing_enhanced(zillow_url: str, city_config: dict) -> dict:
    """Scrape a single listing with enhanced data from brokerage sites."""
    print(f"\n  Fetching Zillow listing...")
    
    # Step 1: Get Zillow data
    response = scraper_api_get(zillow_url, render_js=True)
    if response.status_code != 200:
        print(f"    Failed to fetch Zillow page: {response.status_code}")
        return None
    
    listing = extract_zillow_listing_data(response.text, zillow_url, city_config)
    
    if not listing.get('address') or not listing.get('price'):
        print(f"    Missing essential data")
        return None
    
    print(f"    ✓ {listing['address']}")
    print(f"      Price: ${listing['price']:,}")
    print(f"      Agent: {listing.get('agent_name', 'N/A')} @ {listing.get('brokerage', 'N/A')}")
    
    # Schools disabled for now
    # Remove temporary field
    if 'actual_city' in listing:
        del listing['actual_city']
    
    # Step 3: Find and scrape brokerage listing
    brokerage = listing.get('brokerage', '')
    if brokerage:
        print(f"    Looking for {brokerage} listing...")
        brokerage_url = find_brokerage_listing(
            listing['address'],
            listing['city'],
            listing['state'],
            brokerage
        )
        
        if brokerage_url:
            print(f"      Found: {brokerage_url[:60]}...")
            listing['brokerage_url'] = brokerage_url
            
            brokerage_data = scrape_brokerage(brokerage_url, brokerage)
            
            if brokerage_data.get('email'):
                listing['agent_email'] = brokerage_data['email']
                print(f"      ✓ Email: {brokerage_data['email']}")
            
            if brokerage_data.get('images'):
                listing['image_urls'] = brokerage_data['images']
                print(f"      ✓ Found {len(brokerage_data['images'])} high-quality images")
            else:
                listing['image_urls'] = listing.get('zillow_image_urls', [])
        else:
            print(f"      No brokerage listing found, using Zillow images")
            listing['image_urls'] = listing.get('zillow_image_urls', [])
    else:
        listing['image_urls'] = listing.get('zillow_image_urls', [])
    
    # Clean up
    if 'zillow_image_urls' in listing:
        del listing['zillow_image_urls']
    
    return listing


def build_zillow_search_url(region: str) -> str:
    """Build Zillow search URL sorted by newest."""
    search_state = {
        "pagination": {},
        "isMapVisible": False,
        "filterState": {
            "price": {"min": MIN_PRICE},
            "sortSelection": {"value": "days"},
            "isAllHomes": {"value": True},
        },
        "isListVisible": True,
    }
    
    return f"https://www.zillow.com/{region}/?{urlencode({'searchQueryState': json.dumps(search_state)})}"


def run_enhanced_scrape(cities: list, limit_per_city: int = 3, reprocess_existing: bool = False):
    """Run enhanced scrape for specified cities."""
    print(f"\n{'#'*60}")
    print(f"ENHANCED REAL ESTATE SCRAPER")
    print(f"{'#'*60}")
    print(f"Cities: {cities}")
    print(f"Limit per city: {limit_per_city}")
    print(f"Reprocess existing: {reprocess_existing}")
    
    all_listings = []
    
    for city_key in cities:
        config = CITIES[city_key]
        print(f"\n{'='*60}")
        print(f"SCRAPING: {config['name']}, {config['state']}")
        print(f"{'='*60}")
        
        # Get search results
        search_url = build_zillow_search_url(config['zillow_region'])
        print(f"Fetching search results...")
        
        response = scraper_api_get(search_url, render_js=True)
        if response.status_code != 200:
            print(f"Search failed: {response.status_code}")
            continue
        
        listing_urls = extract_listing_urls_from_zillow_search(response.text)
        print(f"Found {len(listing_urls)} listings")
        
        collected = 0
        for url in listing_urls:
            if collected >= limit_per_city:
                break
            
            if not reprocess_existing and is_duplicate(url):
                print(f"\n  SKIP (exists): {url[:50]}...")
                continue
            
            print(f"\n  [{collected+1}/{limit_per_city}] {url[:60]}...")
            
            listing = scrape_listing_enhanced(url, config)
            
            if listing:
                # Download images
                city_folder = city_key
                address_folder = sanitize_address(listing.get('address', 'unknown'))
                image_dir = BASE_DIR / city_folder / address_folder
                
                image_urls = listing.get('image_urls', [])
                local_paths = []
                
                if image_urls:
                    print(f"    Downloading {min(len(image_urls), 20)} images...")
                    for i, img_url in enumerate(image_urls[:20]):
                        filename = f"img_{i+1:02d}.jpg"
                        save_path = image_dir / filename
                        if download_image(img_url, save_path):
                            local_paths.append(str(save_path.relative_to(BASE_DIR)))
                        time.sleep(0.3)
                    print(f"      Saved {len(local_paths)} images")
                
                listing['local_image_paths'] = local_paths
                
                # Save to database
                listing_id = save_listing(listing)
                if listing_id:
                    print(f"    ✓ Saved as listing #{listing_id}")
                    all_listings.append(listing)
                    collected += 1
            
            time.sleep(2)  # Rate limit
    
    print(f"\n{'#'*60}")
    print(f"SCRAPE COMPLETE")
    print(f"Total listings: {len(all_listings)}")
    print(f"{'#'*60}")
    
    return all_listings


if __name__ == "__main__":
    import sys
    
    # Default: Miami (3) + Orange County (3)
    cities = ['miami', 'orange_county']
    limit = 3
    reprocess = '--reprocess' in sys.argv
    
    run_enhanced_scrape(cities, limit_per_city=limit, reprocess_existing=reprocess)
