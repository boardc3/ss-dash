# Luxury Real Estate Listings Dashboard

A web-based viewer for luxury real estate listings ($3M+) aggregated from Zillow.

## Features

- **Grid View**: Browse all listings with sorting and filtering by city
- **Detail Pages**: Full property information including schools, financials, and photos
- **Image Enhancement**: AI-powered image upscaling and modernization
- **Website Generation**: Auto-generate marketing websites for individual properties

## Setup

1. Install dependencies:
```bash
pip install flask python-dotenv requests beautifulsoup4
```

2. Create `.env` file with API keys:
```
SCRAPER_API_KEY=your_scraper_api_key
GOOGLE_API_KEY=your_google_api_key
```

3. Initialize the database and scrape listings:
```bash
python scraper.py
```

4. Run the viewer:
```bash
python app.py
```

5. Open http://localhost:5003

## Cities Supported

- Orange County, CA
- Miami, FL
- Los Angeles, CA
- Palm Springs, CA
- New York City, NY
- Washington DC

## Files

- `app.py` - Flask web application
- `database.py` - SQLite database schema and operations
- `scraper.py` - Zillow scraper using ScraperAPI
- `enhanced_scraper.py` - Enhanced scraper with additional data extraction
- `site_generator.py` - Marketing website generator
- `email_finder.py` - Agent email lookup utility
