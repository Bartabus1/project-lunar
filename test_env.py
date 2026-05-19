import os
import sys
from dotenv import load_dotenv

# Load environment variables from the .env file
load_dotenv()

def run_diagnostics():
    print("🌙 PROJECT LUNAR: System Diagnostics\n" + "-"*35)
    print(f"Python Version: {sys.version.split()[0]}")
    
    # Check if we meet the v1.0 spec requirement
    major, minor, _ = sys.version_info[:3]
    if major >= 3 and minor >= 11:
        print("Status: ✅ Python version meets system requirements.")
    else:
        print("Status: ❌ Python version is too old. Need 3.11+.")

    # Check for API Keys (Masking output for security)
    kalshi_key = os.getenv("KALSHI_API_KEY_ID")
    claude_key = os.getenv("ANTHROPIC_API_KEY")

    print("\nCredential Check:")
    if kalshi_key and kalshi_key != "your_kalshi_key_id_here":
        print("Kalshi API Key: ✅ Loaded")
    else:
        print("Kalshi API Key: ⚠️ Pending or default template detected")

    if claude_key and claude_key != "your_claude_api_key_here":
        print("Claude API Key: ✅ Loaded")
    else:
        print("Claude API Key: ⚠️ Pending or default template detected")

if __name__ == "__main__":
    run_diagnostics()