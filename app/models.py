from app import db


class Favorite(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    item_type = db.Column(db.String(20), nullable=False)

    item_id = db.Column(db.Integer, nullable=False)

    item_name = db.Column(db.String(100), nullable=False)

    __table_args__ = (
        db.UniqueConstraint(
            "item_type",
            "item_id",
            name="unique_favorite"
        ),
    )


class NBATeam(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    api_id = db.Column(
        db.Integer,
        unique=True,
        nullable=False
    )

    data = db.Column(
        db.JSON,
        nullable=False
    )


class NBAGame(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    api_id = db.Column(
        db.Integer,
        unique=True,
        nullable=False
    )

    season = db.Column(
        db.Integer,
        nullable=False
    )

    game_date = db.Column(
        db.String(10),
        nullable=False
    )

    data = db.Column(
        db.JSON,
        nullable=False
    )
