import os
import time
import base64
import requests
import urllib3
from dotenv import load_dotenv
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import rsa, ec, padding

# Silence the Apple LibreSSL warning
urllib3.disable_warnings(urllib3.exceptions.NotOpenSSLWarning)

# Load environment variables securely
load_dotenv()

# Kalshi API Configuration
KALSHI_BASE_URL = "https://external-api.kalshi.com/trade-api/v2"
KALSHI_KEY_ID = os.getenv("KALSHI_API_KEY_ID")
KALSHI_KEY_PATH = os.getenv("KALSHI_PRIVATE_KEY_PATH")

def get_kalshi_auth_headers(method, path):
    """Generates the cryptographic signature required by Kalshi V2 API."""
    with open(KALSHI_KEY_PATH, 'rb') as key_file:
        private_key = serialization.load_pem_private_key(key_file.read(), password=None)
        
    current_time_ms = str(int(time.time() * 1000))
    msg_string = current_time_ms + method + path
    msg_bytes = msg_string.encode('utf-8')

    if isinstance(private_key, rsa.RSAPrivateKey):
        signature = private_key.sign(msg_bytes, padding.PKCS1v15(), hashes.SHA256())
    else:
        signature = private_key.sign(msg_bytes, ec.ECDSA(hashes.SHA256()))
        
    return {
        "KALSHI-ACCESS-KEY": KALSHI_KEY_ID,
        "KALSHI-ACCESS-SIGNATURE": base64.b64encode(signature).decode('utf-8'),
        "KALSHI-ACCESS-TIMESTAMP": current_time_ms,
        "Content-Type": "application/json"
    }

def scan_market_orderbook(ticker, max_spread=5, min_depth=500):
    """Queries the order book and filters out low-probability markets."""
    print(f"\n🔍 Analyzing order book for {ticker}...")
    api_path = f"/markets/{ticker}/orderbook"
    
    headers = get_kalshi_auth_headers("GET", api_path)
    
    try:
        response = requests.get(f"{KALSHI_BASE_URL}{api_path}", headers=headers)
        response.raise_for_status()
        orderbook = response.json().get("orderbook", {})
        
        bids = orderbook.get("bids", [])
        asks = orderbook.get("asks", [])
        
        # If no one is buying or selling, kill it immediately
        if not bids or not asks:
            print("   ❌ REJECTED: Order book is empty (Zero liquidity).")
            return False
            
        # Kalshi orderbook data is formatted as [price_in_cents, quantity]
        highest_bid = bids[0][0]
        lowest_ask = asks[0][0]
        bid_depth = bids[0][1]
        ask_depth = asks[0][1]
        
        spread = lowest_ask - highest_bid
        
        print(f"   📊 Spread: {spread}¢ | Bid Depth: {bid_depth} | Ask Depth: {ask_depth}")
        
        # Filter 1: Is the spread too wide?
        if spread > max_spread:
            print(f"   ❌ REJECTED: Spread too wide ({spread}¢ > {max_spread}¢ limit).")
            return False
            
        # Filter 2: Is the top-level liquidity too thin?
        if bid_depth < min_depth or ask_depth < min_depth:
            print(f"   ❌ REJECTED: Top-level liquidity too thin (< {min_depth} contracts).")
            return False
            
        print("   ✅ PASSED: Market is highly liquid and efficient.")
        return True
        
    except Exception as e:
        print(f"   ❌ API Error: {e}")
        return False

def main():
    print("🌙 Project Lunar — Phase 3: Market Scanner\n" + "-"*40)
    
    # We will feed it the exact output your Llama 3 model just generated
    ai_top_markets = [
        'KXMVESPORTSMULTIGAMEEXTENDED-S20267DE93823EC0-E4F53E656A7', 
        'KXMVESPORTSMULTIGAMEEXTENDED-S2026308DDE0E0CF-E36B50CCCB3', 
        'KXMVESPORTSMULTIGAMEEXTENDED-S2026CCEAD61D4EB-4CB382458F9'
    ]
    
    passed_markets = []
    
    # Run the filtering engine on the AI's picks
    for ticker in ai_top_markets:
        if scan_market_orderbook(ticker):
            passed_markets.append(ticker)
            
    print("\n🎯 Final High-Probability Markets Cleared for Trading:")
    print(passed_markets)

if __name__ == "__main__":
    main()