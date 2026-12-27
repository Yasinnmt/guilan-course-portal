"""WSGI entry point for Guilan Course Portal."""

from __future__ import annotations

import os

from courseapplication import create_app

app = create_app(os.getenv("FLASK_CONFIG", "development"))

if __name__ == "__main__":
    app.run(debug=app.config.get("DEBUG", False))
