"""
Luxury Real Estate Listings Viewer
Grid overview + detailed landing pages.
"""
import json
import sqlite3
import os
import base64
import requests
import time
from pathlib import Path
from flask import Flask, jsonify, send_from_directory, render_template_string, abort, request
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# Google API for image enhancement
GOOGLE_API_KEY = os.getenv('GOOGLE_API_KEY', '')
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "listings.db"

# Main grid page - no images, just data
GRID_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Luxury Real Estate Listings</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: #0f0f1a;
            min-height: 100vh;
            color: #fff;
        }
        
        .header {
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            padding: 25px 40px;
            position: sticky;
            top: 0;
            z-index: 100;
            border-bottom: 1px solid rgba(255,255,255,0.1);
        }
        
        .header h1 {
            font-size: 28px;
            font-weight: 600;
            margin-bottom: 20px;
            background: linear-gradient(90deg, #ffd700, #ff6b6b);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        .controls {
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            align-items: center;
        }
        
        .control-group {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .control-group label {
            font-size: 14px;
            color: rgba(255,255,255,0.7);
        }
        
        select {
            padding: 10px 20px;
            border-radius: 8px;
            border: 1px solid rgba(255,255,255,0.2);
            background: rgba(255,255,255,0.1);
            color: #fff;
            font-size: 14px;
            cursor: pointer;
        }
        
        select option { background: #1a1a2e; }
        
        .stats {
            margin-left: auto;
            font-size: 14px;
            color: rgba(255,255,255,0.6);
        }
        
        .container {
            padding: 30px;
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
            background: rgba(255,255,255,0.02);
            border-radius: 12px;
            overflow: hidden;
        }
        
        th {
            background: rgba(255,255,255,0.05);
            padding: 15px 20px;
            text-align: left;
            font-weight: 600;
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: rgba(255,255,255,0.7);
            border-bottom: 1px solid rgba(255,255,255,0.1);
        }
        
        td {
            padding: 18px 20px;
            border-bottom: 1px solid rgba(255,255,255,0.05);
            font-size: 14px;
        }
        
        tr {
            cursor: pointer;
            transition: background 0.2s;
        }
        
        tr:hover {
            background: rgba(255,215,0,0.05);
        }
        
        .price {
            font-weight: 700;
            font-size: 16px;
            color: #ffd700;
        }
        
        .address {
            font-weight: 500;
        }
        
        .address small {
            display: block;
            color: rgba(255,255,255,0.5);
            font-weight: 400;
            margin-top: 3px;
        }
        
        .specs {
            color: rgba(255,255,255,0.8);
        }
        
        .agent {
            font-size: 13px;
        }
        
        .agent small {
            display: block;
            color: rgba(255,255,255,0.5);
            margin-top: 2px;
        }
        
        .agent-email {
            color: rgba(255,215,0,0.7);
            font-size: 11px;
        }
        
        .mls {
            font-family: monospace;
            font-size: 12px;
            color: rgba(255,255,255,0.5);
        }
        
        .type-badge {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 4px;
            font-size: 11px;
            font-weight: 500;
            background: rgba(255,255,255,0.1);
        }
        
        .images-count {
            text-align: center;
            color: rgba(255,255,255,0.6);
        }
        
        .view-btn {
            color: #ffd700;
            font-weight: 500;
        }
        
        .loading {
            text-align: center;
            padding: 60px;
            color: rgba(255,255,255,0.5);
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>💎 Luxury Real Estate Listings</h1>
        <div class="controls">
            <div class="control-group">
                <label>Sort by:</label>
                <select id="sortBy" onchange="loadListings()">
                    <option value="newest">Newest First</option>
                    <option value="price_desc">Price: High to Low</option>
                    <option value="price_asc">Price: Low to High</option>
                    <option value="location">Location (A-Z)</option>
                </select>
            </div>
            <div class="control-group">
                <label>City:</label>
                <select id="filterCity" onchange="loadListings()">
                    <option value="all">All Cities</option>
                    <option value="Miami">Miami</option>
                    <option value="Orange County">Orange County</option>
                    <option value="Los Angeles">Los Angeles</option>
                    <option value="Palm Springs">Palm Springs</option>
                    <option value="New York City">New York City</option>
                    <option value="Newport Beach">Newport Beach</option>
                    <option value="Laguna Beach">Laguna Beach</option>
                    <option value="Hamptons">Hamptons</option>
                    <option value="West Palm Beach">West Palm Beach</option>
                </select>
            </div>
            <div class="stats" id="stats"></div>
        </div>
    </div>
    
    <div class="container">
        <table>
            <thead>
                <tr>
                    <th>Price</th>
                    <th>Address</th>
                    <th>Specs</th>
                    <th>Type</th>
                    <th>Agent</th>
                    <th>MLS #</th>
                    <th>📷</th>
                    <th></th>
                </tr>
            </thead>
            <tbody id="listings">
                <tr><td colspan="8" class="loading">Loading listings...</td></tr>
            </tbody>
        </table>
    </div>

    <script>
        function formatPrice(price) {
            if (price >= 1000000) return '$' + (price / 1000000).toFixed(2) + 'M';
            return '$' + price.toLocaleString();
        }
        
        async function loadListings() {
            const sortBy = document.getElementById('sortBy').value;
            const city = document.getElementById('filterCity').value;
            
            const params = new URLSearchParams({ sort: sortBy });
            if (city !== 'all') params.append('city', city);
            
            const response = await fetch('/api/listings?' + params);
            const data = await response.json();
            
            document.getElementById('stats').textContent = 
                `${data.count} listings | Total: ${formatPrice(data.total_value)}`;
            
            const tbody = document.getElementById('listings');
            
            if (data.listings.length === 0) {
                tbody.innerHTML = '<tr><td colspan="8" class="loading">No listings found</td></tr>';
                return;
            }
            
            tbody.innerHTML = data.listings.map(l => `
                <tr onclick="window.location='/listing/${l.id}'">
                    <td class="price">${formatPrice(l.price)}</td>
                    <td class="address">
                        ${l.address || 'N/A'}
                        <small>${l.city}, ${l.state} ${l.zip_code || ''}</small>
                    </td>
                    <td class="specs">${l.bedrooms || '—'} bd | ${l.bathrooms || '—'} ba | ${l.sqft ? l.sqft.toLocaleString() + ' sf' : '—'}</td>
                    <td><span class="type-badge">${l.property_type || 'N/A'}</span></td>
                    <td class="agent">
                        ${l.agent_name || '—'}
                        <small>${l.agent_phone || ''}</small>
                        ${l.agent_email ? `<small class="agent-email">${l.agent_email}</small>` : ''}
                    </td>
                    <td class="mls">${l.mls_number || '—'}</td>
                    <td class="images-count">${l.image_count || 0}</td>
                    <td class="view-btn">View →</td>
                </tr>
            `).join('');
        }
        
        loadListings();
    </script>
</body>
</html>
"""

# Detail page with full info
DETAIL_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ listing.address }} | Luxury Listings</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: #0f0f1a;
            min-height: 100vh;
            color: #fff;
        }
        
        .back-bar {
            background: rgba(255,255,255,0.05);
            padding: 15px 40px;
            border-bottom: 1px solid rgba(255,255,255,0.1);
        }
        
        .back-bar a {
            color: #ffd700;
            text-decoration: none;
            font-size: 14px;
        }
        
        .hero {
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            padding: 40px;
        }
        
        .hero-content {
            max-width: 1200px;
            margin: 0 auto;
        }
        
        .price {
            font-size: 48px;
            font-weight: 700;
            color: #ffd700;
            margin-bottom: 10px;
        }
        
        .address-main {
            font-size: 28px;
            font-weight: 500;
            margin-bottom: 5px;
        }
        
        .address-sub {
            font-size: 18px;
            color: rgba(255,255,255,0.6);
            margin-bottom: 25px;
        }
        
        .specs-row {
            display: flex;
            gap: 40px;
            flex-wrap: wrap;
        }
        
        .spec-item {
            text-align: center;
        }
        
        .spec-value {
            font-size: 28px;
            font-weight: 600;
        }
        
        .spec-label {
            font-size: 12px;
            color: rgba(255,255,255,0.5);
            text-transform: uppercase;
            margin-top: 5px;
        }
        
        .content {
            max-width: 1200px;
            margin: 0 auto;
            padding: 40px;
        }
        
        .section {
            margin-bottom: 40px;
        }
        
        .section-title {
            font-size: 20px;
            font-weight: 600;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 1px solid rgba(255,255,255,0.1);
        }
        
        .info-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
        }
        
        .info-item {
            background: rgba(255,255,255,0.03);
            padding: 20px;
            border-radius: 8px;
        }
        
        .info-label {
            font-size: 12px;
            color: rgba(255,255,255,0.5);
            text-transform: uppercase;
            margin-bottom: 8px;
        }
        
        .info-value {
            font-size: 16px;
            font-weight: 500;
        }
        
        .description-text {
            line-height: 1.8;
            color: rgba(255,255,255,0.8);
            font-size: 15px;
        }
        
        .agent-card {
            background: rgba(255,215,0,0.1);
            border: 1px solid rgba(255,215,0,0.2);
            border-radius: 12px;
            padding: 25px;
            display: inline-block;
        }
        
        .agent-name {
            font-size: 20px;
            font-weight: 600;
            margin-bottom: 10px;
        }
        
        .agent-detail {
            font-size: 14px;
            color: rgba(255,255,255,0.7);
            margin-bottom: 5px;
        }
        
        .agent-detail a {
            color: #ffd700;
            text-decoration: none;
        }
        
        .images-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
            gap: 15px;
        }
        
        .image-item {
            border-radius: 8px;
            overflow: hidden;
            aspect-ratio: 4/3;
        }
        
        .image-item img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            transition: transform 0.3s;
        }
        
        .image-item:hover img {
            transform: scale(1.05);
        }
        
        .mls-badge {
            display: inline-block;
            background: rgba(255,255,255,0.1);
            padding: 8px 16px;
            border-radius: 6px;
            font-family: monospace;
            font-size: 14px;
            margin-top: 20px;
        }
        
        .schools-list {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
            gap: 20px;
        }
        
        .school-item {
            background: rgba(255,255,255,0.03);
            padding: 20px;
            border-radius: 12px;
            border: 1px solid rgba(255,255,255,0.05);
        }
        
        .school-header {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            margin-bottom: 12px;
        }
        
        .school-name {
            font-weight: 600;
            font-size: 16px;
            flex: 1;
            padding-right: 15px;
        }
        
        .school-score {
            padding: 6px 12px;
            border-radius: 8px;
            font-weight: 700;
            font-size: 14px;
            color: #fff;
            white-space: nowrap;
        }
        
        .school-details-grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 8px;
        }
        
        .school-detail {
            font-size: 13px;
            color: rgba(255,255,255,0.7);
        }
        
        .detail-label {
            color: rgba(255,255,255,0.5);
        }
        
        .assigned-badge {
            color: #22c55e;
            font-weight: 500;
        }
        
        .school-link {
            display: inline-block;
            margin-top: 12px;
            font-size: 13px;
            color: #ffd700;
            text-decoration: none;
        }
        
        .school-link:hover {
            text-decoration: underline;
        }
        
        .features-list {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
        }
        
        .feature-tag {
            background: rgba(255,255,255,0.05);
            padding: 8px 16px;
            border-radius: 20px;
            font-size: 13px;
        }
        
        .source-link {
            margin-top: 30px;
            padding-top: 30px;
            border-top: 1px solid rgba(255,255,255,0.1);
        }
        
        .source-link a {
            color: #ffd700;
            text-decoration: none;
            font-size: 14px;
        }
        
        .upgrade-btn {
            display: inline-block;
            background: linear-gradient(135deg, #ffd700 0%, #ff6b6b 100%);
            color: #000;
            padding: 15px 30px;
            border-radius: 8px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            border: none;
            margin-top: 20px;
            transition: transform 0.2s, box-shadow 0.2s;
        }
        
        .upgrade-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(255, 215, 0, 0.3);
        }
        
        .upgrade-btn:disabled {
            opacity: 0.6;
            cursor: not-allowed;
            transform: none;
        }
        
        .upgrade-progress {
            margin-top: 20px;
            padding: 20px;
            background: rgba(255,255,255,0.05);
            border-radius: 12px;
            display: none;
        }
        
        .progress-bar {
            height: 8px;
            background: rgba(255,255,255,0.1);
            border-radius: 4px;
            overflow: hidden;
            margin: 15px 0;
        }
        
        .progress-fill {
            height: 100%;
            background: linear-gradient(90deg, #ffd700, #ff6b6b);
            width: 0%;
            transition: width 0.3s;
        }
        
        .progress-status {
            font-size: 14px;
            color: rgba(255,255,255,0.7);
        }
        
        .upscaled-section {
            margin-top: 30px;
            padding-top: 30px;
            border-top: 1px solid rgba(255,255,255,0.1);
        }
        
        .upscaled-title {
            font-size: 20px;
            font-weight: 600;
            margin-bottom: 20px;
            color: #ffd700;
        }
    </style>
</head>
<body>
    <div class="back-bar">
        <a href="/">← Back to All Listings</a>
    </div>
    
    <div class="hero">
        <div class="hero-content">
            <div class="price">${{ "{:,.0f}".format(listing.price) }}</div>
            <div class="address-main">{{ listing.address }}</div>
            <div class="address-sub">{{ listing.city }}, {{ listing.state }} {{ listing.zip_code or '' }}</div>
            
            <div class="specs-row">
                <div class="spec-item">
                    <div class="spec-value">{{ listing.bedrooms or '—' }}</div>
                    <div class="spec-label">Bedrooms</div>
                </div>
                <div class="spec-item">
                    <div class="spec-value">{{ listing.bathrooms or '—' }}</div>
                    <div class="spec-label">Bathrooms</div>
                </div>
                <div class="spec-item">
                    <div class="spec-value">{{ "{:,}".format(listing.sqft) if listing.sqft else '—' }}</div>
                    <div class="spec-label">Sq Ft</div>
                </div>
                <div class="spec-item">
                    <div class="spec-value">{{ listing.lot_size or '—' }}</div>
                    <div class="spec-label">Lot Size</div>
                </div>
                <div class="spec-item">
                    <div class="spec-value">{{ listing.year_built or '—' }}</div>
                    <div class="spec-label">Year Built</div>
                </div>
                <div class="spec-item">
                    <div class="spec-value">{{ listing.property_type or '—' }}</div>
                    <div class="spec-label">Property Type</div>
                </div>
            </div>
            
            {% if listing.mls_number %}
            <div class="mls-badge">MLS# {{ listing.mls_number }}</div>
            {% endif %}
        </div>
    </div>
    
    <div class="content">
        {% if listing.description %}
        <div class="section">
            <div class="section-title">Description</div>
            <p class="description-text">{{ listing.description }}</p>
        </div>
        {% endif %}
        
        {% if listing.agent_name %}
        <div class="section">
            <div class="section-title">Listing Agent</div>
            <div class="agent-card">
                <div class="agent-name">{{ listing.agent_name }}</div>
                {% if listing.agent_phone %}
                <div class="agent-detail">📞 <a href="tel:{{ listing.agent_phone }}">{{ listing.agent_phone }}</a></div>
                {% endif %}
                {% if listing.agent_email %}
                <div class="agent-detail">✉️ <a href="mailto:{{ listing.agent_email }}">{{ listing.agent_email }}</a></div>
                {% endif %}
                {% if listing.brokerage %}
                <div class="agent-detail">🏢 {{ listing.brokerage }}</div>
                {% endif %}
            </div>
        </div>
        {% endif %}
        
        <div class="section">
            <div class="section-title">Property Details</div>
            <div class="info-grid">
                <div class="info-item">
                    <div class="info-label">Address</div>
                    <div class="info-value">{{ listing.address }}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">City</div>
                    <div class="info-value">{{ listing.city }}, {{ listing.state }}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">ZIP Code</div>
                    <div class="info-value">{{ listing.zip_code or '—' }}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">Neighborhood</div>
                    <div class="info-value">{{ listing.neighborhood or '—' }}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">Days on Market</div>
                    <div class="info-value">{{ listing.days_on_zillow or '—' }}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">Views / Saves</div>
                    <div class="info-value">{{ listing.views or '—' }} / {{ listing.saves or '—' }}</div>
                </div>
            </div>
        </div>
        
        {% if listing.hoa_fee or listing.zestimate or listing.rent_zestimate or listing.annual_tax %}
        <div class="section">
            <div class="section-title">💰 Financial Details</div>
            <div class="info-grid">
                {% if listing.hoa_fee %}
                <div class="info-item">
                    <div class="info-label">HOA Fee</div>
                    <div class="info-value">${{ listing.hoa_fee }}/mo</div>
                </div>
                {% endif %}
                {% if listing.zestimate %}
                <div class="info-item">
                    <div class="info-label">Zestimate</div>
                    <div class="info-value">${{ "{:,.0f}".format(listing.zestimate|int) }}</div>
                </div>
                {% endif %}
                {% if listing.rent_zestimate %}
                <div class="info-item">
                    <div class="info-label">Rent Zestimate</div>
                    <div class="info-value">${{ "{:,.0f}".format(listing.rent_zestimate|int) }}/mo</div>
                </div>
                {% endif %}
                {% if listing.annual_tax %}
                <div class="info-item">
                    <div class="info-label">Tax Rate</div>
                    <div class="info-value">{{ listing.annual_tax }}%</div>
                </div>
                {% endif %}
                {% if listing.tax_assessed_value %}
                <div class="info-item">
                    <div class="info-label">Tax Assessed Value</div>
                    <div class="info-value">${{ "{:,.0f}".format(listing.tax_assessed_value|int) }}</div>
                </div>
                {% endif %}
            </div>
        </div>
        {% endif %}
        
        {% if listing.walk_score or listing.transit_score or listing.bike_score %}
        <div class="section">
            <div class="section-title">📍 Location Scores</div>
            <div class="info-grid">
                {% if listing.walk_score %}
                <div class="info-item">
                    <div class="info-label">Walk Score</div>
                    <div class="info-value">{{ listing.walk_score }}/100</div>
                </div>
                {% endif %}
                {% if listing.transit_score %}
                <div class="info-item">
                    <div class="info-label">Transit Score</div>
                    <div class="info-value">{{ listing.transit_score }}/100</div>
                </div>
                {% endif %}
                {% if listing.bike_score %}
                <div class="info-item">
                    <div class="info-label">Bike Score</div>
                    <div class="info-value">{{ listing.bike_score }}/100</div>
                </div>
                {% endif %}
            </div>
        </div>
        {% endif %}
        
        {% if listing.heating or listing.cooling or listing.parking or listing.pool or listing.waterfront %}
        <div class="section">
            <div class="section-title">🏠 Property Features</div>
            <div class="info-grid">
                {% if listing.heating %}
                <div class="info-item">
                    <div class="info-label">Heating</div>
                    <div class="info-value">{{ listing.heating }}</div>
                </div>
                {% endif %}
                {% if listing.cooling %}
                <div class="info-item">
                    <div class="info-label">Cooling</div>
                    <div class="info-value">{{ listing.cooling }}</div>
                </div>
                {% endif %}
                {% if listing.parking %}
                <div class="info-item">
                    <div class="info-label">Parking</div>
                    <div class="info-value">{{ listing.parking }}</div>
                </div>
                {% endif %}
                {% if listing.garage_spaces %}
                <div class="info-item">
                    <div class="info-label">Garage Spaces</div>
                    <div class="info-value">{{ listing.garage_spaces }}</div>
                </div>
                {% endif %}
                {% if listing.pool %}
                <div class="info-item">
                    <div class="info-label">Pool</div>
                    <div class="info-value">{{ listing.pool }}</div>
                </div>
                {% endif %}
                {% if listing.waterfront %}
                <div class="info-item">
                    <div class="info-label">Waterfront</div>
                    <div class="info-value">{{ listing.waterfront }}</div>
                </div>
                {% endif %}
                {% if listing.view %}
                <div class="info-item">
                    <div class="info-label">View</div>
                    <div class="info-value">{{ listing.view }}</div>
                </div>
                {% endif %}
                {% if listing.stories %}
                <div class="info-item">
                    <div class="info-label">Stories</div>
                    <div class="info-value">{{ listing.stories }}</div>
                </div>
                {% endif %}
                {% if listing.architectural_style %}
                <div class="info-item">
                    <div class="info-label">Style</div>
                    <div class="info-value">{{ listing.architectural_style }}</div>
                </div>
                {% endif %}
                {% if listing.flooring %}
                <div class="info-item">
                    <div class="info-label">Flooring</div>
                    <div class="info-value">{{ listing.flooring }}</div>
                </div>
                {% endif %}
            </div>
        </div>
        {% endif %}
        
        {% if schools %}
        <div class="section">
            <div class="section-title">🏫 Schools & Scores</div>
            <div class="schools-list">
                {% for school in schools %}
                <div class="school-item">
                    <div class="school-header">
                        <div class="school-name">{{ school.name }}</div>
                        {% if school.greatschools_rating or school.rating %}
                        <div class="school-score" style="background: {% if (school.greatschools_rating or school.rating)|int >= 8 %}#22c55e{% elif (school.greatschools_rating or school.rating)|int >= 5 %}#eab308{% else %}#ef4444{% endif %}">
                            {{ school.greatschools_rating or school.rating }}/10
                        </div>
                        {% endif %}
                    </div>
                    <div class="school-details-grid">
                        <div class="school-detail">
                            <span class="detail-label">Level:</span> {{ school.level or school.grades or '—' }}
                        </div>
                        <div class="school-detail">
                            <span class="detail-label">Type:</span> {{ school.type or '—' }}
                        </div>
                        <div class="school-detail">
                            <span class="detail-label">Distance:</span> {{ school.distance or '—' }}
                        </div>
                        {% if school.is_assigned %}
                        <div class="school-detail">
                            <span class="assigned-badge">✓ Assigned School</span>
                        </div>
                        {% endif %}
                        {% if school.student_teacher_ratio %}
                        <div class="school-detail">
                            <span class="detail-label">Student/Teacher:</span> {{ school.student_teacher_ratio }}:1
                        </div>
                        {% endif %}
                        {% if school.total_students %}
                        <div class="school-detail">
                            <span class="detail-label">Enrollment:</span> {{ school.total_students }}
                        </div>
                        {% endif %}
                        {% if school.parent_rating %}
                        <div class="school-detail">
                            <span class="detail-label">Parent Rating:</span> {{ school.parent_rating }}/5
                        </div>
                        {% endif %}
                    </div>
                    {% if school.link %}
                    <a href="{{ school.link }}" target="_blank" class="school-link">View on GreatSchools →</a>
                    {% endif %}
                </div>
                {% endfor %}
            </div>
        </div>
        {% endif %}
        
        {% if features %}
        <div class="section">
            <div class="section-title">Features</div>
            <div class="features-list">
                {% for feature in features %}
                <span class="feature-tag">{{ feature }}</span>
                {% endfor %}
            </div>
        </div>
        {% endif %}
        
        {% if images %}
        <div class="section">
            <div class="section-title">Photos ({{ images | length }})</div>
            <div class="images-grid" id="original-images">
                {% for img in images %}
                <div class="image-item">
                    <img src="/images/{{ img }}" alt="Property photo" loading="lazy">
                </div>
                {% endfor %}
            </div>
            
            <div style="display: flex; gap: 15px; flex-wrap: wrap;">
                <button class="upgrade-btn" id="upgradeBtn" onclick="upgradeImages({{ listing.id }}, 'enhance')">
                    ✨ UPGRADE PICTURES
                </button>
                <button class="upgrade-btn" id="modernizeBtn" onclick="upgradeImages({{ listing.id }}, 'modernize')" style="background: linear-gradient(135deg, #8b5cf6 0%, #ec4899 100%);">
                    🏠 MODERNIZE & IMPROVE
                </button>
                <button class="upgrade-btn" id="generateSiteBtn" onclick="generateWebsite({{ listing.id }})" style="background: linear-gradient(135deg, #10b981 0%, #059669 100%);">
                    🌐 GENERATE WEBSITE
                </button>
            </div>
            
            <div class="upgrade-progress" id="siteProgress" style="display: none;">
                <div class="progress-status" id="siteProgressStatus">Initializing...</div>
                <div class="progress-bar">
                    <div class="progress-fill" id="siteProgressFill"></div>
                </div>
                <div id="siteResult" style="margin-top: 15px;"></div>
            </div>
            
            <div class="upgrade-progress" id="upgradeProgress">
                <div class="progress-status" id="progressStatus">Initializing...</div>
                <div class="progress-bar">
                    <div class="progress-fill" id="progressFill"></div>
                </div>
            </div>
            
            <div class="upscaled-section" id="upscaledSection" style="display: none;">
                <div class="upscaled-title">✨ Enhanced Photos</div>
                <div class="images-grid" id="upscaledImages"></div>
            </div>
            
            <div class="upscaled-section" id="modernizedSection" style="display: none;">
                <div class="upscaled-title" style="color: #8b5cf6;">🏠 Modernized & Improved</div>
                <div class="images-grid" id="modernizedImages"></div>
            </div>
        </div>
        {% endif %}
        
        {% if listing.source_url %}
        <div class="source-link">
            <a href="{{ listing.source_url }}" target="_blank">View Original Listing on {{ listing.source | title }} →</a>
        </div>
        {% endif %}
    </div>
    
    <script>
        async function upgradeImages(listingId, mode) {
            const btn = mode === 'enhance' ? document.getElementById('upgradeBtn') : document.getElementById('modernizeBtn');
            const otherBtn = mode === 'enhance' ? document.getElementById('modernizeBtn') : document.getElementById('upgradeBtn');
            const progress = document.getElementById('upgradeProgress');
            const progressFill = document.getElementById('progressFill');
            const progressStatus = document.getElementById('progressStatus');
            const targetSection = mode === 'enhance' ? document.getElementById('upscaledSection') : document.getElementById('modernizedSection');
            const targetImages = mode === 'enhance' ? document.getElementById('upscaledImages') : document.getElementById('modernizedImages');
            
            const originalText = btn.textContent;
            btn.disabled = true;
            otherBtn.disabled = true;
            btn.textContent = '⏳ Processing...';
            progress.style.display = 'block';
            progressFill.style.width = '0%';
            progressStatus.textContent = mode === 'enhance' ? 'Starting image enhancement...' : 'Starting modernization...';
            
            try {
                // Start the upgrade process
                const response = await fetch(`/api/upgrade-images/${listingId}?mode=${mode}`, {
                    method: 'POST'
                });
                
                if (!response.ok) {
                    const error = await response.json();
                    throw new Error(error.error || 'Upgrade failed');
                }
                
                // Poll for progress
                let complete = false;
                while (!complete) {
                    await new Promise(r => setTimeout(r, 2000));
                    
                    const statusResp = await fetch(`/api/upgrade-status/${listingId}?mode=${mode}`);
                    const status = await statusResp.json();
                    
                    progressFill.style.width = status.progress + '%';
                    progressStatus.textContent = status.message;
                    
                    if (status.complete) {
                        complete = true;
                        
                        const images = mode === 'enhance' ? status.upscaled_images : status.modernized_images;
                        if (images && images.length > 0) {
                            targetSection.style.display = 'block';
                            targetImages.innerHTML = images.map(img => 
                                `<div class="image-item"><img src="/images/${img}" alt="${mode === 'enhance' ? 'Enhanced' : 'Modernized'} photo" loading="lazy"></div>`
                            ).join('');
                        }
                        
                        btn.textContent = mode === 'enhance' ? '✅ Upgrade Complete' : '✅ Modernized';
                        progressStatus.textContent = `${mode === 'enhance' ? 'Enhanced' : 'Modernized'} ${images ? images.length : 0} images!`;
                        otherBtn.disabled = false;
                    }
                    
                    if (status.error) {
                        throw new Error(status.error);
                    }
                }
            } catch (error) {
                progressStatus.textContent = '❌ Error: ' + error.message;
                btn.textContent = originalText;
                btn.disabled = false;
                otherBtn.disabled = false;
            }
        }
        
        async function generateWebsite(listingId) {
            const btn = document.getElementById('generateSiteBtn');
            const progress = document.getElementById('siteProgress');
            const progressFill = document.getElementById('siteProgressFill');
            const progressStatus = document.getElementById('siteProgressStatus');
            const siteResult = document.getElementById('siteResult');
            
            const originalText = btn.textContent;
            btn.disabled = true;
            btn.textContent = '⏳ Generating...';
            progress.style.display = 'block';
            progressFill.style.width = '0%';
            progressStatus.textContent = 'Starting website generation...';
            siteResult.innerHTML = '';
            
            try {
                // Start generation
                const response = await fetch(`/api/generate-site/${listingId}`, {
                    method: 'POST'
                });
                
                if (!response.ok) {
                    const error = await response.json();
                    throw new Error(error.error || 'Generation failed');
                }
                
                // Poll for progress
                let complete = false;
                while (!complete) {
                    await new Promise(r => setTimeout(r, 1500));
                    
                    const statusResp = await fetch(`/api/generate-site-status/${listingId}`);
                    const status = await statusResp.json();
                    
                    if (status.step && status.total) {
                        const percent = Math.round((status.step / status.total) * 100);
                        progressFill.style.width = percent + '%';
                    }
                    progressStatus.textContent = status.message || 'Processing...';
                    
                    if (status.complete) {
                        complete = true;
                        
                        if (status.result && status.result.success) {
                            progressFill.style.width = '100%';
                            btn.textContent = '✅ Website Ready';
                            progressStatus.textContent = 'Website generated successfully!';
                            siteResult.innerHTML = `
                                <div style="background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.3); border-radius: 8px; padding: 20px; margin-top: 15px;">
                                    <div style="font-size: 18px; font-weight: 600; color: #10b981; margin-bottom: 10px;">🎉 Website Generated!</div>
                                    <div style="margin-bottom: 15px;">
                                        <span style="color: rgba(255,255,255,0.6);">URL:</span>
                                        <a href="${status.result.url}" target="_blank" style="color: #ffd700; font-size: 18px; font-weight: 600; margin-left: 10px;">${status.result.url}</a>
                                    </div>
                                    <div style="font-size: 13px; color: rgba(255,255,255,0.5);">
                                        📁 ${status.result.site_path}<br>
                                        📸 ${status.result.original_images} original photos, ${status.result.modernized_images} modernized
                                    </div>
                                    <a href="${status.result.url}" target="_blank" style="display: inline-block; margin-top: 15px; background: #10b981; color: #fff; padding: 12px 24px; border-radius: 6px; text-decoration: none; font-weight: 600;">
                                        Open Website →
                                    </a>
                                </div>
                            `;
                        } else {
                            throw new Error(status.error || 'Generation failed');
                        }
                    }
                    
                    if (status.error) {
                        throw new Error(status.error);
                    }
                }
            } catch (error) {
                progressStatus.textContent = '❌ Error: ' + error.message;
                btn.textContent = originalText;
                btn.disabled = false;
            }
        }
        
        // Check if processed images already exist on page load
        (async function() {
            const listingId = {{ listing.id }};
            
            // Check enhanced
            const enhanceResp = await fetch(`/api/upgrade-status/${listingId}?mode=enhance`);
            const enhanceStatus = await enhanceResp.json();
            
            if (enhanceStatus.upscaled_images && enhanceStatus.upscaled_images.length > 0) {
                const upscaledSection = document.getElementById('upscaledSection');
                const upscaledImages = document.getElementById('upscaledImages');
                const btn = document.getElementById('upgradeBtn');
                
                upscaledSection.style.display = 'block';
                upscaledImages.innerHTML = enhanceStatus.upscaled_images.map(img => 
                    `<div class="image-item"><img src="/images/${img}" alt="Enhanced photo" loading="lazy"></div>`
                ).join('');
                btn.textContent = '✅ Already Enhanced';
                btn.disabled = true;
            }
            
            // Check modernized
            const modernResp = await fetch(`/api/upgrade-status/${listingId}?mode=modernize`);
            const modernStatus = await modernResp.json();
            
            if (modernStatus.modernized_images && modernStatus.modernized_images.length > 0) {
                const modernizedSection = document.getElementById('modernizedSection');
                const modernizedImages = document.getElementById('modernizedImages');
                const btn = document.getElementById('modernizeBtn');
                
                modernizedSection.style.display = 'block';
                modernizedImages.innerHTML = modernStatus.modernized_images.map(img => 
                    `<div class="image-item"><img src="/images/${img}" alt="Modernized photo" loading="lazy"></div>`
                ).join('');
                btn.textContent = '✅ Already Modernized';
                btn.disabled = true;
            }
        })();
    </script>
</body>
</html>
"""


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.route('/')
def index():
    return render_template_string(GRID_TEMPLATE)


def format_json_field(value):
    """Convert JSON array/object to readable string."""
    if not value:
        return value
    try:
        parsed = json.loads(value) if isinstance(value, str) else value
        if isinstance(parsed, list):
            return ', '.join(str(item) for item in parsed if item)
        elif isinstance(parsed, dict):
            return ', '.join(f"{k}: {v}" for k, v in parsed.items() if v)
        return str(parsed)
    except (json.JSONDecodeError, TypeError):
        return value


@app.route('/listing/<int:listing_id>')
def listing_detail(listing_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM listings WHERE id = ?", (listing_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        abort(404)
    
    listing = dict(row)
    
    # Parse JSON fields
    schools = []
    features = []
    images = []
    
    if listing.get('schools'):
        try:
            schools = json.loads(listing['schools'])
        except:
            pass
    
    if listing.get('features'):
        try:
            features = json.loads(listing['features'])
        except:
            pass
    
    if listing.get('local_image_paths'):
        try:
            images = json.loads(listing['local_image_paths'])
        except:
            pass
    
    # Format array fields as comma-separated strings
    array_fields = ['parking', 'heating', 'cooling', 'appliances', 'flooring', 
                    'laundry', 'pool', 'waterfront', 'view', 'basement',
                    'construction_materials', 'roof', 'architectural_style']
    for field in array_fields:
        if listing.get(field):
            listing[field] = format_json_field(listing[field])
    
    return render_template_string(
        DETAIL_TEMPLATE,
        listing=listing,
        schools=schools,
        features=features,
        images=images
    )


@app.route('/api/listings')
def get_listings():
    from flask import request
    
    sort_by = request.args.get('sort', 'newest')
    city_filter = request.args.get('city', None)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = "SELECT * FROM listings WHERE 1=1"
    params = []
    
    if city_filter:
        query += " AND city = ?"
        params.append(city_filter)
    
    if sort_by == 'newest':
        query += " ORDER BY scraped_at DESC"
    elif sort_by == 'price_desc':
        query += " ORDER BY price DESC"
    elif sort_by == 'price_asc':
        query += " ORDER BY price ASC"
    elif sort_by == 'location':
        query += " ORDER BY city ASC, address ASC"
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    
    listings = []
    total_value = 0
    
    for row in rows:
        listing = dict(row)
        
        # Count images
        image_count = 0
        if listing.get('local_image_paths'):
            try:
                images = json.loads(listing['local_image_paths'])
                image_count = len(images)
            except:
                pass
        listing['image_count'] = image_count
        
        total_value += listing.get('price', 0)
        listings.append(listing)
    
    conn.close()
    
    return jsonify({
        'listings': listings,
        'total_value': total_value,
        'count': len(listings)
    })


@app.route('/images/<path:filepath>')
def serve_image(filepath):
    return send_from_directory(BASE_DIR, filepath)


# Track upgrade progress per listing
upgrade_progress = {}

ENHANCE_PROMPT = """Edit this real estate photo: Maintain the exact same scene and composition but enhance it as if it were taken by an extremely high end photographer with perfect dynamic lighting and the lens that appeals to most buyers of super high end homes. Improve lighting and make colors more vibrant. Do not add HDR effects. Return the enhanced image."""

MODERNIZE_PROMPT = """
You are performing a top-tier luxury redesign of this real estate photo as if the project has been re-executed by a world-class, highest-end interior designer AND architect who specialize exclusively in $10M+ ultra-luxury residences (think: architectural digest-level work, private client, no budget constraints, museum-level detailing).

PRIMARY MISSION: Transform the space into the highest tier of modern luxury design while preserving the room's exact structure and photography conditions. The finished image MUST look significantly nicer, more expensive, more refined, and more professionally designed than the original—without looking artificial, over-styled, or generically "staged."

ABSOLUTE NON-NEGOTIABLE CONSTRAINTS (MUST NOT CHANGE):
- Keep the EXACT SAME image dimensions, framing, and resolution.
- Keep the EXACT SAME camera angle, lens perspective, and vantage point.
- Keep the EXACT SAME architecture, wall positions, openings, ceiling height, and structural layout.
- Keep the EXACT SAME spatial configuration (nothing moved that changes room geometry).
- Do NOT add new doors/windows, remove doors/windows, change room boundaries, or alter structural elements.
- The result must look like the same room photographed from the same spot—only redesigned to ultra-luxury.

DESIGN STANDARD: This must appear indistinguishable from a $10M+ home professionally designed by an elite architect/interior designer team and photographed for a luxury publication. Every surface, edge, junction, hardware selection, and lighting choice should feel intentional, bespoke, and cohesive.

CORE PRINCIPLE: Upgrade EVERYTHING—materials, finishes, fixtures, hardware, lighting, furnishings, styling—while maintaining impeccable restraint and taste. No "cheap luxury cues," no random glam. Quiet luxury. Architectural clarity. Cohesive palette. Perfect execution.

REDESIGN REQUIREMENTS (DO ALL OF THESE, CONSISTENTLY):

1) ARCHITECTURAL FINISH UPGRADE (WITHOUT CHANGING ARCHITECTURE)
- Walls: Upgrade to flawless high-end finishes (plaster, refined paint, designer wallcovering) appropriate to the room.
- Trim: Add or refine premium trim language (thin reveals, elegant baseboards/casing, subtle crown if appropriate), but do not change the room geometry.
- Ceilings: Elevate with luxury detailing (coffered/beamed/architectural trim language) ONLY if it fits the existing style and does not alter perceived room height unnaturally.
- Transitions: Ensure all material transitions are clean, premium, and architecturally correct (no awkward seams).

2) FLOORS & STONEWORK
- Flooring must be upgraded to premium wide-plank hardwood, natural stone, or top-tier tile appropriate to the room's function.
- If stone is present anywhere (counters, surrounds, backsplashes), use book-matched marble/quartzite or equally premium natural materials with realistic veining and correct scale.

3) FIXTURES, HARDWARE, AND "SMALL DETAILS" (EVERY SINGLE ONE)
Upgrade every visible "touch point" to designer-grade:
- Door hardware: brushed brass / unlacquered brass / matte black (tastefully chosen and consistent).
- Cabinet hardware: designer pulls/knobs scaled properly; consistent finish family.
- Plumbing fixtures: Waterworks / Kallista / Dornbracht-level sophistication.
- Lighting: replace all basic fixtures with elegant statement pieces + architectural lighting strategy.
- Switches/outlets: premium, flush, or designer plates; no cheap plastic plates.
- Vents/registers/grilles: refined, minimal, and consistent with the luxury language.
- Hinges, rails, tracks: upgraded and harmonious (nothing builder-basic remains).

4) LIGHTING DESIGN (THIS IS CRITICAL)
The lighting must feel like an architect planned it:
- Layered lighting: ambient + accent + decorative.
- Warm, controlled color temperature; soft highlights; no harsh glare.
- Add subtle architectural lighting where appropriate (cove glow, picture lights, under-cabinet lighting, or recessed strategy) WITHOUT changing ceiling structure.
- Ensure all lighting appears physically plausible and consistent with shadows and reflections.

5) FURNITURE, SOFT GOODS, AND SCALE
Replace furnishings with contemporary, high-end pieces that fit the room proportionally:
- Sofas/chairs: refined silhouettes; premium upholstery; no bulky mass-market shapes.
- Tables: luxury materials (walnut, marble, stone, metal accents) with correct scale.
- Rugs: natural fiber or silk; appropriately sized; elevated texture; crisp edges.
- Window treatments: custom drapery / roman shades / designer blinds with perfect hang and believable fabric.
- Bedding (if applicable): hotel-grade linens, layered textures, tailored and pristine.

6) COLOR, PALETTE, AND MATERIAL HARMONY
- Curate a cohesive, restrained luxury palette: neutrals with depth, subtle contrast, intentional accents.
- Use material harmony: wood tone temperature, metal finishes, stone veining, textile textures must all coordinate.
- Avoid trendy, loud, or cheap-looking combinations.

7) ART, ACCESSORIES, AND STYLING (CURATED, NOT CLUTTERED)
- Wall art: properly scaled, high-end, positioned correctly; no generic prints.
- Decor objects: curated designer accessories (books, vessels, sculptural objects) with restraint.
- Greenery: mature, architectural plant choices in designer planters (not tiny or artificial-looking).
- Mirrors: statement mirror if appropriate; elegant frame; correct reflection behavior.
- Styling must feel "wealthy and intentional," not staged or busy.

FUNCTIONAL INTEGRITY (MUST MAINTAIN):
- A kitchen remains a kitchen; bedroom remains a bedroom; living room remains a living room.
- Do NOT convert room type or add features that change how the room is used.

QUALITY BAR: WHAT "MUST" BE TRUE IN THE FINAL IMAGE
- The redesign must look materially expensive and architecturally coherent.
- Everything should feel bespoke, intentional, and professionally executed.
- It must look cleaner, calmer, richer, and more elevated than the original.
- No visible cheap elements remain.
- The final result MUST look much nicer than the original—this is not optional.

POSITIVES (DO THESE)
- Do elevate the room into "quiet luxury" with exceptional material authenticity.
- Do ensure perfect proportions, scaling, and placement of furnishings and decor.
- Do ensure lighting feels designed, warm, and editorial.
- Do ensure finishes feel real (grain, veining, reflections, shadow behavior).
- Do ensure the space looks like it was redesigned by an architect + top interior designer team.

NEGATIVES (DO NOT DO THESE)
- Do NOT change the room layout, architecture, or camera angle.
- Do NOT distort geometry or alter the perceived dimensions.
- Do NOT use obvious AI artifacts, painterly textures, or unrealistic reflections.
- Do NOT over-style, over-clutter, or add random decorative noise.
- Do NOT use cheap "luxury signals" (gaudy chandeliers, tacky glam, random gold everywhere).
- Do NOT introduce mismatched finishes (mixed metals without intention).
- Do NOT create generic staging that looks like a furniture catalog.
- Do NOT add people, text, logos, watermarks, or signage.

FINAL INSTRUCTION: Return only the transformed image of the same room from the same viewpoint—now executed at the highest level of luxury design, as if completed by the most elite designer and architect in the world.
"""

def enhance_image_with_gemini(image_path, output_path, mode='enhance'):
    """Enhance or modernize a single image using Google Gemini."""
    if not GOOGLE_API_KEY:
        raise ValueError("GOOGLE_API_KEY not set in .env file")
    
    # Read the image
    with open(image_path, 'rb') as f:
        image_data = base64.b64encode(f.read()).decode('utf-8')
    
    # Determine mime type
    ext = image_path.suffix.lower()
    mime_type = 'image/jpeg' if ext in ['.jpg', '.jpeg'] else 'image/png'
    
    # Call Gemini image generation model
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp-image-generation:generateContent?key={GOOGLE_API_KEY}"
    
    prompt = MODERNIZE_PROMPT if mode == 'modernize' else ENHANCE_PROMPT
    
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {
                    "inlineData": {
                        "mimeType": mime_type,
                        "data": image_data
                    }
                }
            ]
        }],
        "generationConfig": {
            "responseModalities": ["TEXT", "IMAGE"]
        }
    }
    
    response = requests.post(url, json=payload, timeout=120)
    
    if response.status_code != 200:
        raise Exception(f"Gemini API error: {response.status_code} - {response.text[:200]}")
    
    result = response.json()
    
    # Extract the image from response
    if 'candidates' in result and len(result['candidates']) > 0:
        parts = result['candidates'][0].get('content', {}).get('parts', [])
        for part in parts:
            if 'inlineData' in part:
                img_data = base64.b64decode(part['inlineData']['data'])
                output_path.parent.mkdir(parents=True, exist_ok=True)
                with open(output_path, 'wb') as f:
                    f.write(img_data)
                return True
    
    raise Exception("No image in Gemini response")


@app.route('/api/upgrade-images/<int:listing_id>', methods=['POST'])
def upgrade_images(listing_id):
    """Start the image upgrade process for a listing."""
    global upgrade_progress
    
    mode = request.args.get('mode', 'enhance')  # 'enhance' or 'modernize'
    
    if not GOOGLE_API_KEY:
        return jsonify({'error': 'GOOGLE_API_KEY not configured. Add it to .env file.'}), 400
    
    # Get listing images
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT local_image_paths FROM listings WHERE id = ?", (listing_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row or not row['local_image_paths']:
        return jsonify({'error': 'No images found'}), 404
    
    try:
        images = json.loads(row['local_image_paths'])
    except:
        return jsonify({'error': 'Invalid image data'}), 400
    
    # Use unique key for mode
    progress_key = f"{listing_id}_{mode}"
    
    # Initialize progress tracking
    upgrade_progress[progress_key] = {
        'total': len(images),
        'current': 0,
        'complete': False,
        'error': None,
        'message': 'Starting...',
        'upscaled_images': [],
        'modernized_images': [],
        'mode': mode
    }
    
    # Process in background thread
    import threading
    def process_images():
        global upgrade_progress
        try:
            output_paths = []
            folder_name = 'upscaled' if mode == 'enhance' else 'modernized'
            action_word = 'Enhancing' if mode == 'enhance' else 'Modernizing'
            
            for i, img_path in enumerate(images):
                upgrade_progress[progress_key]['current'] = i
                upgrade_progress[progress_key]['message'] = f'{action_word} image {i+1} of {len(images)}...'
                upgrade_progress[progress_key]['progress'] = int((i / len(images)) * 100)
                
                input_path = BASE_DIR / img_path
                
                # Create output path
                parts = img_path.split('/')
                if len(parts) >= 2:
                    output_dir = '/'.join(parts[:-1]) + f'/{folder_name}'
                    output_rel_path = output_dir + '/' + parts[-1]
                else:
                    output_rel_path = f'{folder_name}/' + img_path
                
                output_path = BASE_DIR / output_rel_path
                
                try:
                    enhance_image_with_gemini(input_path, output_path, mode=mode)
                    output_paths.append(output_rel_path)
                except Exception as e:
                    print(f"Error processing {img_path}: {e}")
                    # Continue with next image
                
                time.sleep(1)  # Rate limiting
            
            if mode == 'enhance':
                upgrade_progress[progress_key]['upscaled_images'] = output_paths
            else:
                upgrade_progress[progress_key]['modernized_images'] = output_paths
            
            upgrade_progress[progress_key]['complete'] = True
            upgrade_progress[progress_key]['progress'] = 100
            upgrade_progress[progress_key]['message'] = f'{"Enhanced" if mode == "enhance" else "Modernized"} {len(output_paths)} images!'
            
        except Exception as e:
            upgrade_progress[progress_key]['error'] = str(e)
            upgrade_progress[progress_key]['complete'] = True
    
    thread = threading.Thread(target=process_images)
    thread.start()
    
    return jsonify({'status': 'started', 'total_images': len(images), 'mode': mode})


@app.route('/api/upgrade-status/<int:listing_id>')
def upgrade_status(listing_id):
    """Get the status of an upgrade in progress or check for existing processed images."""
    global upgrade_progress
    
    mode = request.args.get('mode', 'enhance')
    progress_key = f"{listing_id}_{mode}"
    folder_name = 'upscaled' if mode == 'enhance' else 'modernized'
    
    # Check if upgrade is in progress
    if progress_key in upgrade_progress:
        return jsonify(upgrade_progress[progress_key])
    
    # Check for existing processed images
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT local_image_paths FROM listings WHERE id = ?", (listing_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row or not row['local_image_paths']:
        return jsonify({'complete': True, 'upscaled_images': [], 'modernized_images': [], 'progress': 100})
    
    try:
        images = json.loads(row['local_image_paths'])
    except:
        return jsonify({'complete': True, 'upscaled_images': [], 'modernized_images': [], 'progress': 100})
    
    # Look for existing processed images
    processed_images = []
    for img_path in images:
        parts = img_path.split('/')
        if len(parts) >= 2:
            processed_path = '/'.join(parts[:-1]) + f'/{folder_name}/' + parts[-1]
        else:
            processed_path = f'{folder_name}/' + img_path
        
        if (BASE_DIR / processed_path).exists():
            processed_images.append(processed_path)
    
    result = {
        'complete': True,
        'progress': 100,
        'message': f'{len(processed_images)} {"enhanced" if mode == "enhance" else "modernized"} images available'
    }
    
    if mode == 'enhance':
        result['upscaled_images'] = processed_images
    else:
        result['modernized_images'] = processed_images
    
    return jsonify(result)


# Site generation progress tracking
site_generation_progress = {}

@app.route('/api/generate-site/<int:listing_id>', methods=['POST'])
def generate_site_endpoint(listing_id):
    """Start generating a property website for a listing."""
    global site_generation_progress
    
    from site_generator import generate_site
    
    # Initialize progress tracking
    site_generation_progress[listing_id] = {
        'step': 0,
        'total': 10,
        'message': 'Starting...',
        'complete': False,
        'error': None,
        'result': None
    }
    
    def progress_callback(step, total, message):
        site_generation_progress[listing_id] = {
            'step': step,
            'total': total,
            'message': message,
            'complete': False,
            'error': None,
            'result': None
        }
    
    # Run generation in background thread
    import threading
    def run_generation():
        try:
            result = generate_site(listing_id, DB_PATH, progress_callback)
            site_generation_progress[listing_id]['complete'] = True
            site_generation_progress[listing_id]['result'] = result
            if not result['success']:
                site_generation_progress[listing_id]['error'] = result.get('error')
        except Exception as e:
            site_generation_progress[listing_id]['complete'] = True
            site_generation_progress[listing_id]['error'] = str(e)
    
    thread = threading.Thread(target=run_generation)
    thread.start()
    
    return jsonify({'status': 'started', 'listing_id': listing_id})


@app.route('/api/generate-site-status/<int:listing_id>')
def generate_site_status(listing_id):
    """Get the status of site generation."""
    global site_generation_progress
    
    if listing_id not in site_generation_progress:
        return jsonify({'error': 'No generation in progress', 'complete': True})
    
    return jsonify(site_generation_progress[listing_id])


if __name__ == '__main__':
    print("\n" + "="*60)
    print("🏠 LUXURY REAL ESTATE LISTINGS VIEWER")
    print("="*60)
    print(f"\n📂 Database: {DB_PATH}")
    print(f"🌐 Open in browser: http://localhost:5003")
    print("\nPress Ctrl+C to stop the server\n")
    app.run(debug=True, port=5003, use_reloader=False)
