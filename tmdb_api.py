"""
TMDB reviews client for movies and TV.
Reads API key from .streamlit/secrets.toml ([tmdb].api_key) or env TMDB_API_KEY.
"""

import os
import time
from typing import Dict, List, Optional, Tuple
import requests

TMDB_BASE = "https://api.themoviedb.org/3"
_RATE_DELAY = 0.25  # seconds between calls to be nice
