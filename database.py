"""
Database module for luxury real estate listings.
"""
import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "listings.db"


def get_connection():
    """Get database connection with row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """Initialize the database schema."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            source_id TEXT,
            source_url TEXT UNIQUE,
            zpid TEXT,
            address TEXT NOT NULL,
            city TEXT NOT NULL,
            state TEXT,
            zip_code TEXT,
            neighborhood TEXT,
            price INTEGER NOT NULL,
            bedrooms REAL,
            bathrooms REAL,
            sqft INTEGER,
            lot_size TEXT,
            year_built INTEGER,
            property_type TEXT,
            description TEXT,
            listing_date TEXT,
            mls_number TEXT,
            days_on_zillow TEXT,
            views TEXT,
            saves TEXT,
            
            -- Agent & Brokerage
            agent_name TEXT,
            agent_phone TEXT,
            agent_email TEXT,
            brokerage TEXT,
            brokerage_url TEXT,
            broker_phone TEXT,
            
            -- Financial
            hoa_fee TEXT,
            tax_assessed_value TEXT,
            annual_tax TEXT,
            zestimate TEXT,
            rent_zestimate TEXT,
            
            -- Schools (JSON array with ratings/scores)
            schools TEXT,
            
            -- Property Features
            heating TEXT,
            cooling TEXT,
            parking TEXT,
            garage_spaces TEXT,
            stories TEXT,
            basement TEXT,
            architectural_style TEXT,
            construction_materials TEXT,
            roof TEXT,
            flooring TEXT,
            appliances TEXT,
            laundry TEXT,
            pool TEXT,
            waterfront TEXT,
            view TEXT,
            
            -- Scores
            walk_score TEXT,
            transit_score TEXT,
            bike_score TEXT,
            
            -- Location
            latitude REAL,
            longitude REAL,
            
            -- Legacy/Other
            features TEXT,
            image_urls TEXT,
            local_image_paths TEXT,
            raw_data TEXT,
            scraped_at TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_listings_city ON listings(city)
    """)
    
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_listings_price ON listings(price)
    """)
    
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_listings_scraped ON listings(scraped_at)
    """)
    
    conn.commit()
    conn.close()
    print(f"Database initialized at {DB_PATH}")


def insert_listing(listing_data: dict) -> int:
    """Insert a listing into the database. Returns the listing ID."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Serialize JSON fields
    if 'features' in listing_data and isinstance(listing_data['features'], list):
        listing_data['features'] = json.dumps(listing_data['features'])
    if 'image_urls' in listing_data and isinstance(listing_data['image_urls'], list):
        listing_data['image_urls'] = json.dumps(listing_data['image_urls'])
    if 'local_image_paths' in listing_data and isinstance(listing_data['local_image_paths'], list):
        listing_data['local_image_paths'] = json.dumps(listing_data['local_image_paths'])
    if 'raw_data' in listing_data and isinstance(listing_data['raw_data'], dict):
        listing_data['raw_data'] = json.dumps(listing_data['raw_data'])
    
    listing_data['scraped_at'] = datetime.utcnow().isoformat()
    
    columns = ', '.join(listing_data.keys())
    placeholders = ', '.join(['?' for _ in listing_data])
    
    try:
        cursor.execute(
            f"INSERT INTO listings ({columns}) VALUES ({placeholders})",
            list(listing_data.values())
        )
        conn.commit()
        listing_id = cursor.lastrowid
    except sqlite3.IntegrityError as e:
        print(f"Duplicate listing skipped: {listing_data.get('address', 'unknown')}")
        listing_id = None
    finally:
        conn.close()
    
    return listing_id


def get_listings_by_city(city: str, limit: int = 50) -> list:
    """Get listings for a specific city."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        "SELECT * FROM listings WHERE city = ? ORDER BY scraped_at DESC LIMIT ?",
        (city, limit)
    )
    
    rows = cursor.fetchall()
    conn.close()
    
    return [dict(row) for row in rows]


def get_listing_count() -> dict:
    """Get count of listings by city."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT city, COUNT(*) as count 
        FROM listings 
        GROUP BY city
    """)
    
    rows = cursor.fetchall()
    conn.close()
    
    return {row['city']: row['count'] for row in rows}


if __name__ == "__main__":
    init_database()
    print("Database ready.")
