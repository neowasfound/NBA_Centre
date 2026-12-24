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

    from app.models import Favorite

    with app.app_context():
        db.create_all()

    return app
