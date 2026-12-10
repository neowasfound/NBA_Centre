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