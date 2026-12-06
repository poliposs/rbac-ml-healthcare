"""Application factory."""
from flask import Flask, render_template
from flask_wtf.csrf import CSRFProtect

from . import auth, db, seed
from .config import load_config

csrf = CSRFProtect()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(test_config if test_config is not None else load_config())

    csrf.init_app(app)   # CSRF check on every POST by default
    db.init_app(app)     # flask init-db command + connection cleanup
    seed.init_app(app)   # flask seed-users command
    app.register_blueprint(auth.bp)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/")
    @auth.login_required
    def index():
        return render_template("index.html")

    return app