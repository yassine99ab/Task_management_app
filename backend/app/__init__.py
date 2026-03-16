from datetime import timedelta

from flask import Flask

from .config import Config
from .extensions import cors, db, jwt


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(
        seconds=app.config.get("JWT_ACCESS_TOKEN_EXPIRES", 86400)
    )

    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": "*"}})

    from .routes import auth, projects, tasks, users

    app.register_blueprint(auth.bp)
    app.register_blueprint(users.bp)
    app.register_blueprint(tasks.bp)
    app.register_blueprint(projects.bp)

    with app.app_context():
        db.create_all()

    return app
