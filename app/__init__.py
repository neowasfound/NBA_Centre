from flask import Flask
from flask_sqlalchemy import SQLAlchemy

from config import Config


db = SQLAlchemy()


def create_app():

    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    from app.routes import main
    app.register_blueprint(main)
    from app.chat import chat
    app.register_blueprint(chat)

    # Import models so the CLI can create their tables when explicitly requested.
    from app import models

    @app.cli.command("init-db")
    def init_db():
        """Create missing database tables outside web server startup."""
        db.create_all()
        print("Database tables are ready.")

    return app
