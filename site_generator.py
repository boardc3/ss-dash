"""
Property Website Generator
Generates a complete React property website from a listing.
"""
import os
import json
import shutil
import subprocess
import requests
from pathlib import Path
from string import Template

# Paths
BASE_DIR = Path(__file__).parent
TEMPLATE_DIR = Path(os.path.expanduser("~/.openclaw/workspace/buena"))
OUTPUT_BASE = Path(os.path.expanduser("~/.openclaw/workspace"))

# Mapbox token for geocoding
MAPBOX_TOKEN = "pk.eyJ1Ijoic2NlbmVzZXRhdGkiLCJhIjoiY21sNXdndjRtMDdqMzNkcHR4Nnk0eDZweSJ9.870ZGEgOvoeNvXq62Pd_Gw"


def geocode_address(query):
    """Get lat/lng for an address using Mapbox."""
    try:
        url = f"https://api.mapbox.com/geocoding/v5/mapbox.places/{requests.utils.quote(query)}.json"
        params = {"access_token": MAPBOX_TOKEN, "limit": 1}
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()
        if data.get("features"):
            coords = data["features"][0]["center"]
            return {"lng": coords[0], "lat": coords[1]}
    except Exception as e:
        print(f"Geocode error for {query}: {e}")
    return None


def get_nearby_pois(lat, lng, city, state):
    """Generate POI categories for the area based on location."""
    # This generates location-specific POIs by geocoding known place types
    categories = []
    
    # Define POI templates per category
    poi_templates = {
        "beaches": {
            "label": "Beaches",
            "search_terms": [
                f"beach near {city} {state}",
                f"state beach {city} {state}",
                f"public beach {city} {state}",
            ]
        },
        "dining": {
            "label": "Dining", 
            "search_terms": [
                f"fine dining restaurant {city} {state}",
                f"seafood restaurant {city} {state}",
                f"steakhouse {city} {state}",
                f"upscale restaurant {city} {state}",
            ]
        },
        "shopping": {
            "label": "Shopping",
            "search_terms": [
                f"luxury shopping {city} {state}",
                f"shopping center {city} {state}",
                f"boutique {city} {state}",
            ]
        },
        "golf": {
            "label": "Golf",
            "search_terms": [
                f"golf club {city} {state}",
                f"golf course {city} {state}",
                f"country club {city} {state}",
            ]
        },
        "culture": {
            "label": "Arts & Culture",
            "search_terms": [
                f"art museum {city} {state}",
                f"theater {city} {state}",
                f"gallery {city} {state}",
            ]
        },
        "resorts": {
            "label": "Resorts & Spas",
            "search_terms": [
                f"luxury resort {city} {state}",
                f"spa resort {city} {state}",
                f"hotel {city} {state}",
            ]
        },
        "schools": {
            "label": "Schools",
            "search_terms": [
                f"high school {city} {state}",
                f"elementary school {city} {state}",
                f"private school {city} {state}",
            ]
        }
    }
    
    for cat_id, cat_data in poi_templates.items():
        items = []
        for search_term in cat_data["search_terms"][:5]:  # Limit searches
            result = geocode_address(search_term)
            if result:
                # Extract place name from search
                name = search_term.replace(f" {city} {state}", "").title()
                items.append({
                    "name": name,
                    "lat": result["lat"],
                    "lng": result["lng"],
                    "note": f"Near {city}"
                })
        
        if items:
            categories.append({
                "id": cat_id,
                "label": cat_data["label"],
                "items": items[:5]  # Max 5 per category
            })
    
    return categories


def generate_property_js(listing):
    """Generate the property.js data file content."""
    address = listing.get("address", "Property")
    city = listing.get("city", "")
    state = listing.get("state", "")
    zip_code = listing.get("zip_code", "")
    price = listing.get("price")
    bedrooms = listing.get("bedrooms")
    bathrooms = listing.get("bathrooms")
    sqft = listing.get("sqft")
    lot_size = listing.get("lot_size")
    year_built = listing.get("year_built")
    property_type = listing.get("property_type", "Single Family")
    lat = listing.get("latitude")
    lng = listing.get("longitude")
    
    # Format price
    price_str = f"${price:,.0f}" if price else "Price Upon Request"
    
    # Get POIs for the area
    pois = []
    if lat and lng:
        pois = get_nearby_pois(lat, lng, city, state)
    
    # Generate compelling copy based on location
    location_name = city or "this area"
    
    property_data = {
        "title": address,
        "subtitle": f"{city}, {state} {zip_code}",
        "address": f"{address}, {city}, {state} {zip_code}",
        "price": price_str,
        "quickFacts": [
            {"label": "Living", "value": f"{sqft:,.0f} sq ft" if sqft else "—"},
            {"label": "Lot", "value": f"{lot_size:,.0f} sq ft" if lot_size else "—"},
            {"label": "Bedrooms", "value": str(int(bedrooms)) if bedrooms else "—"},
            {"label": "Bathrooms", "value": str(int(bathrooms)) if bathrooms else "—"},
            {"label": "Type", "value": property_type.replace("_", " ").title() if property_type else "Home"},
            {"label": "Built", "value": str(int(year_built)) if year_built else "—"},
        ],
        "heroTaglines": [f"Welcome to {address}."],
        "designTeam": [],
        "pillars": [
            {
                "title": f"Location in {city}",
                "body": f"Situated in the heart of {city}, this property offers convenient access to everything the area has to offer."
            },
            {
                "title": "Modern Living",
                "body": "Thoughtfully designed spaces that blend comfort with contemporary style."
            },
            {
                "title": "Indoor-Outdoor Flow",
                "body": "Seamless connection between interior spaces and the outdoors."
            },
        ],
        "moments": [
            {"title": "Morning", "body": "Start your day in this beautiful space."},
            {"title": "Afternoon", "body": "Natural light fills the home."},
            {"title": "Evening", "body": "The perfect place to unwind."},
        ],
        "copy": {
            "heroHeadline": f"Welcome Home.",
            "heroSubhead": f"A beautiful property in {city}, {state}.",
            "storyTitle": f"Life in {city}.",
            "storyBody": f"This {int(bedrooms) if bedrooms else ''} bedroom home offers {int(sqft):,} square feet of living space." if sqft else f"A wonderful home in {city}.",
            "detailsTitle": "The Details",
            "detailsBody": "Every detail has been considered."
        },
        "map": {
            "center": {"lat": lat or 0, "lng": lng or 0},
            "categories": pois
        }
    }
    
    return f"export const PROPERTY = {json.dumps(property_data, indent=2)}\n"


def generate_photo_gallery_jsx(original_count, modernized_count):
    """Generate PhotoGallery.jsx with correct imports."""
    
    # Generate original imports
    original_imports = "\n".join([
        f"import o{i} from '../assets/property/original/photo_{i:02d}.jpg'"
        for i in range(1, original_count + 1)
    ])
    
    # Generate modernized imports (check which files exist)
    modernized_imports = "\n".join([
        f"import m{i} from '../assets/property/modernized/photo_{i:02d}.jpg'"
        for i in range(1, modernized_count + 1)
    ])
    
    # Generate original images array
    original_array = ",\n    ".join([
        f"{{ id: {i}, src: o{i}, alt: 'Photo {i}' }}"
        for i in range(1, original_count + 1)
    ])
    
    # Generate modernized images array  
    modernized_array = ",\n    ".join([
        f"{{ id: {i}, src: m{i}, alt: 'Modernized {i}' }}"
        for i in range(1, modernized_count + 1)
    ])
    
    return f'''import {{ useState }} from 'react'
import {{ X, ChevronLeft, ChevronRight }} from 'lucide-react'
import {{ motion, AnimatePresence }} from 'framer-motion'

// Import original photos
{original_imports}

// Import modernized photos
{modernized_imports if modernized_count > 0 else "// No modernized photos available"}

export default function PhotoGallery() {{
  const [selectedImage, setSelectedImage] = useState(null)
  const [currentIndex, setCurrentIndex] = useState(0)
  const [showModernized, setShowModernized] = useState(false)

  const originalImages = [
    {original_array}
  ]

  const modernizedImages = [
    {modernized_array if modernized_count > 0 else ""}
  ]

  const hasModernized = modernizedImages.length > 0
  const currentImages = (showModernized && hasModernized) ? modernizedImages : originalImages

  const openLightbox = (index) => {{
    setCurrentIndex(index)
    setSelectedImage(currentImages[index])
  }}

  const closeLightbox = () => setSelectedImage(null)

  const nextImage = () => {{
    const next = (currentIndex + 1) % currentImages.length
    setCurrentIndex(next)
    setSelectedImage(currentImages[next])
  }}

  const prevImage = () => {{
    const prev = (currentIndex - 1 + currentImages.length) % currentImages.length
    setCurrentIndex(prev)
    setSelectedImage(currentImages[prev])
  }}

  return (
    <section id="gallery" className="py-24 lg:py-32 bg-coastal-shell">
      <div className="max-w-7xl mx-auto px-6 lg:px-8">
        <motion.div
          initial={{{{ opacity: 0, y: 30 }}}}
          whileInView={{{{ opacity: 1, y: 0 }}}}
          viewport={{{{ once: true }}}}
          transition={{{{ duration: 0.8 }}}}
          className="mb-16 max-w-2xl"
        >
          <p className="eyebrow mb-4">Gallery</p>
          <h2 className="font-display text-4xl md:text-5xl font-light text-coastal-deep tracking-tight mb-6">
            Explore every detail.
          </h2>
          <p className="text-coastal-sea text-lg leading-relaxed">
            {{originalImages.length}} photographs of this property.
          </p>
        </motion.div>

        {{hasModernized && (
          <div className="mb-10 flex items-center gap-4">
            <span className="text-sm text-coastal-sea">Current photos</span>
            <button
              onClick={{() => setShowModernized(!showModernized)}}
              className={{`relative w-14 h-7 rounded-full transition-colors duration-300 ${{
                showModernized ? 'bg-accent-gold' : 'bg-coastal-driftwood/30'
              }}`}}
            >
              <span className={{`absolute top-1 w-5 h-5 rounded-full bg-white shadow transition-transform duration-300 ${{
                showModernized ? 'translate-x-8' : 'translate-x-1'
              }}`}} />
            </button>
            <span className="text-sm text-coastal-sea">
              {{showModernized ? 'AI-reimagined vision' : 'Show reimagined'}}
            </span>
          </div>
        )}}

        <motion.div
          key={{showModernized ? 'modernized' : 'original'}}
          initial={{{{ opacity: 0 }}}}
          animate={{{{ opacity: 1 }}}}
          className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3 lg:gap-4"
        >
          {{currentImages.map((image, index) => (
            <motion.div
              key={{image.id}}
              initial={{{{ opacity: 0, y: 20 }}}}
              whileInView={{{{ opacity: 1, y: 0 }}}}
              viewport={{{{ once: true }}}}
              className="img-coastal aspect-square cursor-pointer group relative"
              onClick={{() => openLightbox(index)}}
            >
              <img src={{image.src}} alt={{image.alt}} loading="lazy" className="w-full h-full object-cover" />
              <div className="absolute inset-0 bg-coastal-deep/0 group-hover:bg-coastal-deep/20 transition-colors" />
            </motion.div>
          ))}}
        </motion.div>

        <AnimatePresence>
          {{selectedImage && (
            <motion.div
              initial={{{{ opacity: 0 }}}}
              animate={{{{ opacity: 1 }}}}
              exit={{{{ opacity: 0 }}}}
              className="fixed inset-0 bg-coastal-deep/95 z-50 flex items-center justify-center p-4"
              onClick={{closeLightbox}}
            >
              <button onClick={{closeLightbox}} className="absolute top-6 right-6 text-white/80 hover:text-white p-2">
                <X size={{28}} />
              </button>
              <button onClick={{(e) => {{ e.stopPropagation(); prevImage() }}}} className="absolute left-4 text-white/60 hover:text-white p-2">
                <ChevronLeft size={{36}} />
              </button>
              <button onClick={{(e) => {{ e.stopPropagation(); nextImage() }}}} className="absolute right-4 text-white/60 hover:text-white p-2">
                <ChevronRight size={{36}} />
              </button>
              <motion.div initial={{{{ scale: 0.95 }}}} animate={{{{ scale: 1 }}}} className="max-w-5xl w-full" onClick={{(e) => e.stopPropagation()}}>
                <img src={{selectedImage.src}} alt={{selectedImage.alt}} className="w-full max-h-[80vh] object-contain" />
                <div className="text-center mt-6 text-white/60 text-sm">{{currentIndex + 1}} of {{currentImages.length}}</div>
              </motion.div>
            </motion.div>
          )}}
        </AnimatePresence>
      </div>
    </section>
  )
}}
'''


def generate_hero_gallery_jsx(image_count):
    """Generate HeroGallery.jsx with photo carousel."""
    # Use first 5 images for hero
    hero_count = min(5, image_count)
    
    imports = "\n".join([
        f"import img{i} from '../assets/property/original/photo_{i:02d}.jpg'"
        for i in range(1, hero_count + 1)
    ])
    
    images_array = ",\n  ".join([
        f"{{ src: img{i}, alt: 'Property photo {i}' }}"
        for i in range(1, hero_count + 1)
    ])
    
    return f'''import {{ useState, useEffect }} from 'react'
import {{ motion, AnimatePresence }} from 'framer-motion'
import {{ PROPERTY }} from '../data/property'

{imports}

const heroImages = [
  {images_array}
]

export default function HeroGallery() {{
  const [currentIndex, setCurrentIndex] = useState(0)

  useEffect(() => {{
    const timer = setInterval(() => {{
      setCurrentIndex((prev) => (prev + 1) % heroImages.length)
    }}, 6000)
    return () => clearInterval(timer)
  }}, [])

  return (
    <section className="relative h-screen min-h-[700px] overflow-hidden">
      <AnimatePresence mode="wait">
        <motion.div
          key={{currentIndex}}
          initial={{{{ opacity: 0, scale: 1.1 }}}}
          animate={{{{ opacity: 1, scale: 1 }}}}
          exit={{{{ opacity: 0 }}}}
          transition={{{{ duration: 1.5, ease: [0.25, 0.1, 0.25, 1] }}}}
          className="absolute inset-0"
        >
          <img src={{heroImages[currentIndex].src}} alt={{heroImages[currentIndex].alt}} className="w-full h-full object-cover" />
        </motion.div>
      </AnimatePresence>

      <div className="absolute inset-0 bg-gradient-to-b from-coastal-shell/30 via-transparent to-coastal-shell/80" />
      <div className="absolute inset-0 bg-gradient-to-r from-coastal-shell/40 via-transparent to-transparent" />

      <div className="absolute inset-0 flex flex-col justify-end pb-24 lg:pb-32">
        <div className="max-w-7xl mx-auto px-6 lg:px-8 w-full">
          <motion.div initial={{{{ opacity: 0, y: 40 }}}} animate={{{{ opacity: 1, y: 0 }}}} transition={{{{ duration: 1, delay: 0.3 }}}}>
            <p className="eyebrow mb-4 text-coastal-deep/70">{{PROPERTY.subtitle}}</p>
            <h1 className="font-display text-5xl md:text-6xl lg:text-7xl font-light text-coastal-deep tracking-tight leading-[1.1] mb-6">
              {{PROPERTY.copy.heroHeadline}}
            </h1>
            <p className="font-body text-lg md:text-xl text-coastal-sea/80 max-w-xl mb-8 leading-relaxed">
              {{PROPERTY.copy.heroSubhead}}
            </p>
            <div className="flex flex-wrap items-center gap-8 mb-10">
              <p className="font-display text-4xl md:text-5xl font-light text-coastal-deep">{{PROPERTY.price}}</p>
              <div className="h-12 w-px bg-coastal-driftwood/30 hidden md:block" />
              <div className="flex flex-wrap gap-6 text-sm text-coastal-sea">
                {{PROPERTY.quickFacts.slice(0, 4).map((fact, i) => (
                  <div key={{i}}>
                    <span className="font-medium text-coastal-deep">{{fact.value}}</span>
                    <span className="text-coastal-driftwood ml-1">{{fact.label}}</span>
                  </div>
                ))}}
              </div>
            </div>
            <div className="flex flex-wrap gap-4">
              <a href="#contact" className="btn-coastal">Schedule a Showing</a>
              <a href="#gallery" className="btn-outline-coastal">View Gallery</a>
            </div>
          </motion.div>
        </div>
      </div>

      <div className="absolute bottom-8 left-1/2 -translate-x-1/2 flex gap-2">
        {{heroImages.map((_, i) => (
          <button
            key={{i}}
            onClick={{() => setCurrentIndex(i)}}
            className={{`w-12 h-1 rounded-full transition-all duration-500 ${{i === currentIndex ? 'bg-coastal-deep' : 'bg-coastal-deep/20'}}`}}
          />
        ))}}
      </div>
    </section>
  )
}}
'''


def generate_site(listing_id, db_path, progress_callback=None):
    """
    Generate a complete property website for a listing.
    
    Args:
        listing_id: Database ID of the listing
        db_path: Path to the SQLite database
        progress_callback: Optional function to report progress (step, total, message)
    
    Returns:
        dict with 'success', 'site_path', 'port', 'error'
    """
    import sqlite3
    
    def report(step, total, msg):
        if progress_callback:
            progress_callback(step, total, msg)
        print(f"[{step}/{total}] {msg}")
    
    total_steps = 10
    
    try:
        # Step 1: Get listing data
        report(1, total_steps, "Loading listing data...")
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM listings WHERE id = ?", (listing_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return {"success": False, "error": f"Listing {listing_id} not found"}
        
        listing = dict(row)
        
        # Step 2: Create site directory
        report(2, total_steps, "Creating site directory...")
        address_slug = (listing.get("address") or f"listing-{listing_id}").lower()
        address_slug = "".join(c if c.isalnum() or c == "-" else "-" for c in address_slug)
        address_slug = "-".join(filter(None, address_slug.split("-")))[:50]
        
        site_dir = OUTPUT_BASE / f"{address_slug}-site"
        
        # Remove existing site directory if it exists
        if site_dir.exists():
            shutil.rmtree(site_dir)
        
        # Step 3: Copy template
        report(3, total_steps, "Copying template...")
        shutil.copytree(
            TEMPLATE_DIR,
            site_dir,
            ignore=shutil.ignore_patterns('.git', 'node_modules', 'dist', '.DS_Store')
        )
        
        # Step 4: Copy images
        report(4, total_steps, "Copying images...")
        original_dir = site_dir / "src/assets/property/original"
        modernized_dir = site_dir / "src/assets/property/modernized"
        original_dir.mkdir(parents=True, exist_ok=True)
        modernized_dir.mkdir(parents=True, exist_ok=True)
        
        # Get image paths from listing
        image_paths = []
        if listing.get("local_image_paths"):
            try:
                image_paths = json.loads(listing["local_image_paths"])
            except:
                pass
        
        original_count = 0
        modernized_count = 0
        
        for img_path in image_paths:
            src = BASE_DIR / img_path
            if src.exists():
                original_count += 1
                dest = original_dir / f"photo_{original_count:02d}.jpg"
                shutil.copy2(src, dest)
                
                # Check for modernized version
                mod_src = src.parent / "modernized" / src.name
                if mod_src.exists():
                    modernized_count += 1
                    mod_dest = modernized_dir / f"photo_{modernized_count:02d}.jpg"
                    shutil.copy2(mod_src, mod_dest)
        
        report(4, total_steps, f"Copied {original_count} original, {modernized_count} modernized images")
        
        # Step 5: Generate property.js
        report(5, total_steps, "Generating property data...")
        property_js = generate_property_js(listing)
        (site_dir / "src/data/property.js").write_text(property_js)
        
        # Step 6: Generate components
        report(6, total_steps, "Generating components...")
        
        # PhotoGallery
        gallery_jsx = generate_photo_gallery_jsx(original_count, modernized_count)
        (site_dir / "src/components/PhotoGallery.jsx").write_text(gallery_jsx)
        
        # HeroGallery
        hero_jsx = generate_hero_gallery_jsx(original_count)
        (site_dir / "src/components/HeroGallery.jsx").write_text(hero_jsx)
        
        # Step 7: Update App.jsx
        report(7, total_steps, "Updating App.jsx...")
        app_jsx = '''import { useState, useEffect } from 'react'
import Navbar from './components/Navbar'
import HeroGallery from './components/HeroGallery'
import PhotoGallery from './components/PhotoGallery'
import MapboxNeighborhood from './components/MapboxNeighborhood'
import ContactSection from './components/ContactSection'
import Footer from './components/Footer'

function App() {
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const handleScroll = () => setScrolled(window.scrollY > 50)
    window.addEventListener('scroll', handleScroll)
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  return (
    <div className="min-h-screen">
      <Navbar scrolled={scrolled} />
      <main>
        <HeroGallery />
        <PhotoGallery />
        <MapboxNeighborhood />
        <ContactSection />
      </main>
      <Footer />
    </div>
  )
}

export default App
'''
        (site_dir / "src/App.jsx").write_text(app_jsx)
        
        # Step 8: Create .env
        report(8, total_steps, "Creating .env...")
        env_content = f"VITE_MAPBOX_TOKEN={MAPBOX_TOKEN}\n"
        (site_dir / ".env").write_text(env_content)
        
        # Step 9: Install dependencies
        report(9, total_steps, "Installing dependencies...")
        subprocess.run(
            ["npm", "install"],
            cwd=site_dir,
            capture_output=True,
            timeout=120
        )
        
        # Step 10: Start dev server
        report(10, total_steps, "Starting dev server...")
        
        # Find available port
        import socket
        port = 3000
        for p in range(3000, 3100):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(('localhost', p)) != 0:
                    port = p
                    break
        
        # Start server in background
        process = subprocess.Popen(
            ["npm", "run", "dev", "--", "--port", str(port)],
            cwd=site_dir,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        
        # Wait a moment for server to start
        import time
        time.sleep(3)
        
        return {
            "success": True,
            "site_path": str(site_dir),
            "port": port,
            "url": f"http://localhost:{port}",
            "pid": process.pid,
            "original_images": original_count,
            "modernized_images": modernized_count
        }
        
    except Exception as e:
        import traceback
        return {
            "success": False,
            "error": str(e),
            "traceback": traceback.format_exc()
        }


if __name__ == "__main__":
    # Test with a listing
    import sys
    if len(sys.argv) > 1:
        listing_id = int(sys.argv[1])
        result = generate_site(listing_id, BASE_DIR / "listings.db")
        print(json.dumps(result, indent=2))
    else:
        print("Usage: python site_generator.py <listing_id>")
