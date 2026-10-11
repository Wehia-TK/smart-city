"""Vercel entry point: serves the demo server's Flask app as a Python serverless function.

vercel.json routes /api/* here; Flask sees the original path, so its routes work unchanged.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend", "demo_server"))

from app import app  # noqa: E402,F401  (Vercel looks for a WSGI callable named `app`)
