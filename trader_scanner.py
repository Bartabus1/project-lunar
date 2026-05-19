import os
import time
import json
import base64
import requests
import urllib3
from dotenv import load_dotenv
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import rsa, ec, padding

# Silence warnings & Load config
urllib3.disable_warnings(urllib3.exceptions.NotOpenSSLWarning)
load_dotenv()

# Configuration
KALSHI_BASE_URL = "https://external-api.kalshi.com/trade-api/v2"
KALSHI_KEY_ID = os.getenv("KALSHI_API_KEY_ID")
KALSHI_KEY_PATH = os.getenv("KALSHI_PRIVATE_KEY_PATH")
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3"  # Using standard llama3 installed on your machine

# ─── AUTH & DATA HELPERS ──────────────────────────────────────
def get_kalshi_auth_headers(method, path):
    with open(KALSHI_KEY_PATH, 'rb') as key_file:
        private_key = serialization.load_pem_private_key(key_file.read(), password=None)
    current_time_ms = str(int(time.time() * 1000))
    msg_bytes = (current_time_ms + method + path).encode('utf-8')
    signature = private_key.sign(msg_bytes, padding.PKCS1v15(), hashes.SHA256()) if isinstance(private_key, rsa.RSAPrivateKey) else private_key.sign(msg_bytes, ec.ECDSA(hashes.SHA256()))
    return {
        "KALSHI-ACCESS-KEY": KALSHI_KEY_ID,
        "KALSHI-ACCESS-SIGNATURE": base64.b64encode(signature).decode('utf-8'),
        "KALSHI-ACCESS-TIMESTAMP": current_time_ms,
        "Content-Type": "application/json"
    }

def fetch_and_sieve():
    print("📡 STEP 1: Deploying 'Sniper Method' with Exact Series IDs...")
    
    # 🎯 KALSHI INTERNAL IDS: The API rejects "BTC", it requires "KXBTC"
    target_series = ["KXBTC", "KXETH", "KXCPI", "KXFED", "KXINX", "KXNASDAQ100", "KXGDP", "KXPAYROLLS"]
    
    sieved = []
    total_scanned = 0
    
    for series in target_series:
        path = f"/markets?series_ticker={series}&limit=100&status=open"
        headers = get_kalshi_auth_headers("GET", path)
        
        try:
            res = requests.get(f"{KALSHI_BASE_URL}{path}", headers=headers).json()
            raw = res.get("markets", [])
        except Exception as e:
            print(f"❌ API Error on {series}: {e}")
            continue
            
        total_scanned += len(raw)
        
        # Keep everything from the whitelist.
        sieved.extend(raw)
                
    # Print Diagnostics
    print(f"\n🧹 Sniper Diagnostics:")
    print(f"   -> 🎯 Targeted Series: {', '.join(target_series)}")
    print(f"   -> 📦 Total Contracts Scanned: {total_scanned}")
    print(f"   -> ✅ Actionable Found: {len(sieved)}\n")
    
    # Sort by activity (Volume + Open Interest). 
    sieved.sort(key=lambda x: x.get('open_interest', 0) + x.get('volume', 0), reverse=True)
    
    if sieved:
        print("🔍 Top 3 Targeted Markets Found:")
        for m in sieved[:3]:
            print(f"   -> {m.get('ticker', '')} | Vol: {m.get('volume',0)} / OI: {m.get('open_interest',0)} | Title: {m.get('title', '')[:45]}...")
            
    return sieved[:10]

# ─── AI AGENT ────────────────────────────────────────────────
def analyze_with_ai(markets):
    print("\n🤖 Sending clean data to local AI...")
    start_time = time.time()
    
    # Strip down the payload so llama doesn't choke on massive JSON data strings
    minimized_markets = [
        {
            "ticker": m.get("ticker"),
            "title": m.get("title"),
            "volume": m.get("volume"),
            "open_interest": m.get("open_interest"),
            "yes_bid": m.get("yes_bid"),
            "yes_ask": m.get("yes_ask")
        } for m in markets
    ]
    
    # FORCED PROMPT: Tell the AI it MUST pick 3, even if stats are 0
    prompt = f"""You are an algorithmic trading assistant. Review these Kalshi markets.
    Even if volume or open interest metrics read '0', you MUST select exactly 3 markets that represent the best logical trading opportunities based on their titles and spreads.
    Markets: {json.dumps(minimized_markets)}
    Respond ONLY in valid JSON format. Provide an object with a single key "picks" containing an array of exactly 3 ticker strings.
    Example: {{"picks": ["TICKER1", "TICKER2", "TICKER3"]}}"""
    
    try:
        # MAGIC BULLET: format="json" forces Ollama to return ONLY valid JSON
        payload = {
            "model": MODEL, 
            "prompt": prompt, 
            "stream": False,
            "format": "json" 
        }
        
        res = requests.post(OLLAMA_URL, json=payload)
        
        if res.status_code == 404:
            print(f"❌ Ollama Error: Model '{MODEL}' not found. Open a new terminal and run: ollama pull {MODEL}")
            return []
            
        res.raise_for_status()
        
        content = res.json().get("response", "")
        
        if content:
            parsed_data = json.loads(content)
            picks = parsed_data.get("picks", [])
            
            duration = time.time() - start_time
            print(f"⚡ Local AI Response Time: {duration:.2f} seconds")
            
            # X-RAY DEBUG: If it's still empty, show us what it generated
            if not picks:
                print(f"⚠️ AI generated valid JSON, but the 'picks' list was empty or misnamed. Raw Output: {content}")
                
            return picks
        else:
            print(f"❌ AI returned empty response. Raw API output: {res.text}")
            return []
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Ollama API Connection Error: {e}")
        return []
    except json.JSONDecodeError as e:
        print(f"❌ AI JSON Decoding Error: {e} | Raw Output: {content}")
        return []
    except Exception as e:
        print(f"❌ AI Analysis Parsing Error: {e}")
        return []

# ─── MAIN ENGINE ─────────────────────────────────────────────
def main():
    print("\n🌙 Project Lunar — LIVE Trader Scanner Starting...")
    print("-" * 55)
    
    while True:
        relevant_markets = fetch_and_sieve()
        
        if not relevant_markets:
            print("⚠️ No markets found from targeted series. Sleeping 5 mins.")
            time.sleep(300)
            continue
            
        ai_picks = analyze_with_ai(relevant_markets)
        print(f"\n🎯 Local AI Output (Clean Array): {ai_picks}")
        
        print("\n⏳ Cycle complete. Waiting 10 minutes...")
        time.sleep(600)

if __name__ == "__main__":
    main()