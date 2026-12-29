"""Flask entry point for the Map Routing System.

Serves the interactive Leaflet map interface and exposes the REST API used
by the frontend. Routing business logic lives in the `services` package so
that route handlers stay thin.
"""

import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template

load_dotenv()


def create_app() -> Flask:
    """Application factory: builds and configures the Flask app."""
    app = Flask(__name__)

    app.config.update(
        DEBUG=os.getenv("FLASK_DEBUG", "0") == "1",
        JSON_SORT_KEYS=False,
    )

    @app.get("/")
    def index():
        """Render the map interface."""
        return render_template(
            "index.html",
            map_lat=float(os.getenv("MAP_CENTER_LAT", "8.8972")),
            map_lng=float(os.getenv("MAP_CENTER_LNG", "38.7467")),
        )

    @app.get("/api/health")
    def health():
        """Report backend liveness."""
        return jsonify({"status": "ok", "service": "map-routing"})

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config["DEBUG"])
