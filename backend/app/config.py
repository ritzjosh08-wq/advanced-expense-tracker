import os

# Comma-separated list of allowed frontend origins, e.g. "http://localhost:5173,https://app.example.com".
# Used for CORS and for the Origin check on the /market/live WebSocket.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
