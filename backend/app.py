"""Main Flask application entry point for MediStock AI.

Serves both the REST API (/api/*) and the static HTML/CSS/JS frontend (/).
Run from project root with:  python backend/app.py
"""

import sys
from pathlib import Path

# Allow running directly as `python backend/app.py` from the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from backend.config import Config
from backend.database import ping_db
from backend.routes.auth import auth_bp
from backend.routes.medicines import medicines_bp
from backend.routes.suppliers import suppliers_bp
from backend.routes.transactions import transactions_bp
from backend.routes.dashboard import dashboard_bp


def create_app() -> Flask:
    app = Flask(
        __name__,
        static_folder=str(Config.FRONTEND_DIR),
        static_url_path="",
    )
    app.config.from_object(Config)

    # Allow separate Live Server origins during local development
    CORS(app, resources={r"/api/*": {"origins": Config.CORS_ORIGINS}})

    # Register API blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(medicines_bp)
    app.register_blueprint(suppliers_bp)
    app.register_blueprint(transactions_bp)
    app.register_blueprint(dashboard_bp)

    # Health check endpoint (useful for local debugging and future deployments)
    @app.route("/api/health", methods=["GET"])
    def health_check():
        db_ok, db_msg = ping_db()
        status_code = 200 if db_ok else 503
        return jsonify({
            "service": "MediStock AI API",
            "status": "healthy" if db_ok else "degraded",
            "database": {
                "connected": db_ok,
                "name": Config.MONGO_DB_NAME,
                "message": db_msg,
            },
        }), status_code

    # Serve frontend pages
    @app.route("/")
    def serve_index():
        return send_from_directory(app.static_folder, "index.html")

    @app.route("/<path:path>")
    def serve_static(path: str):
        if path.startswith("api/"):
            return jsonify({"error": "API endpoint not found."}), 404
        full_path = Config.FRONTEND_DIR / path
        if full_path.is_file():
            return send_from_directory(app.static_folder, path)
        return send_from_directory(app.static_folder, "index.html")

    # Clean JSON error handlers for API routes
    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return jsonify({"error": "HTTP method not allowed on this endpoint."}), 405

    @app.errorhandler(500)
    def internal_error(_err):
        return jsonify({"error": "An unexpected server error occurred."}), 500

    return app


app = create_app()

if __name__ == "__main__":
    db_ok, db_msg = ping_db()
    print("=" * 60)
    print("  MediStock AI — Smart Pharmacy Inventory Management")
    print("=" * 60)
    print(f"  Database : {db_msg}")
    print(f"  Frontend : http://localhost:{Config.PORT}")
    print(f"  API Base : http://localhost:{Config.PORT}/api")
    print(f"  Health   : http://localhost:{Config.PORT}/api/health")
    print("=" * 60)
    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.DEBUG)
