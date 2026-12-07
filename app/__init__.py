"""Application factory."""
from flask import Flask, render_template
from flask_wtf.csrf import CSRFProtect

from . import auth, db, routes, seed
from .config import load_config
from .permissions import has_permission

csrf = CSRFProtect()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(test_config if test_config is not None else load_config())

    csrf.init_app(app)   # CSRF check on every POST by default
    db.init_app(app)     # flask init-db command + connection cleanup
    seed.init_app(app)   # flask seed-users command
    app.register_blueprint(auth.bp)
    app.register_blueprint(routes.bp)

    # Lets templates show only the links a role may use (convenience only;
    # the server-side decorator is what actually enforces access).
    app.jinja_env.globals["has_permission"] = has_permission

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("403.html"), 403

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/")
    @auth.login_required
    def index():
        return render_template("index.html")

    return app