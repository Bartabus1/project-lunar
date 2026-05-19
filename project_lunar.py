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
MODEL = "llama3.2"  # Ensure you run 'ollama pull llama3.2' for 5x faster speeds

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
    print("📡 STEP 1: Fetching & Sieving markets from Kalshi...")
    # Max out the limit to 1000 so we see past the spam layer
    path = "/markets?limit=1000&status=open"
    headers = get_kalshi_auth_headers("GET", path)
    
    try:
        res = requests.get(f"{KALSHI_BASE_URL}{path}", headers=headers).json()
        raw = res.get("markets", [])
    except Exception as e:
        print(f"❌ API Error: {e}")
        return []
    
    # HARD EXCLUSION: Strip out the high-frequency multivariate spam entirely
    spam_patterns = ["KXMV", "ESPORTS", "MULTIGAME"]
    sieved = [
        m for m in raw 
        if not any(p in m.get('ticker', '') for p in spam_patterns) 
        and m.get('volume', 0) > 0
    ]
    
    # Sort the remaining clean markets by real trading volume
    sieved.sort(key=lambda x: x.get('volume', 0), reverse=True)
    
    print(f"🧹 Sieved Filter: Cleaned {len(raw)} down to {len(sieved)} actionable markets.")
    return sieved[:10]

# ─── AI AGENT ────────────────────────────────────────────────
def analyze_with_ai(markets):
    print("🤖 Sending clean data to local AI...")
    start_time = time.time()
    
    # Strip down the payload so llama doesn't choke on massive JSON data strings
    minimized_markets = [
        {
            "ticker": m.get("ticker"),
            "title": m.get("title"),
            "volume": m.get("volume"),
            "yes_bid": m.get("yes_bid"),
            "yes_ask": m.get("yes_ask")
        } for m in markets
    ]
    
    prompt = f"""Analyze these Kalshi markets and identify the top 3 with the highest potential for profit based on volume and price liquidity.
    Markets: {json.dumps(minimized_markets)}
    Respond ONLY with a valid JSON array of ticker strings. No chat, no prose. Example: ["TICKER1", "TICKER2"]"""
    
    try:
        res = requests.post(OLLAMA_URL, json={"model": MODEL, "prompt": prompt, "stream": False})
        content = res.json().get("response", "")
        
        # Clean JSON extraction array boundaries
        start_idx = content.find('[')
        end_idx = content.find(']') + 1
        
        duration = time.time() - start_time
        print(f"⚡ Local AI Response Time: {duration:.2f} seconds")
        
        return json.loads(content[start_idx:end_idx])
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
            print("⚠️ No high-volume macro/crypto markets active right now. Sleeping 5 mins.")
            time.sleep(300)
            continue
            
        ai_picks = analyze_with_ai(relevant_markets)
        print(f"\n🎯 Local AI Output (Clean Array): {ai_picks}")
        
        print("\n⏳ Cycle complete. Waiting 10 minutes...")
        time.sleep(600)

if __name__ == "__main__":
    main()