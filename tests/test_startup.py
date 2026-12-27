import unittest
from unittest.mock import patch

from app import create_app
from config import Config


class StartupTests(unittest.TestCase):
    def test_web_app_starts_without_connecting_to_database(self):
        with (
            patch.object(Config, "SQLALCHEMY_DATABASE_URI", "postgresql+psycopg://user:pass@127.0.0.1:1/test"),
            patch("app.db.create_all") as create_all,
        ):
            app = create_app()
            self.assertEqual(app.test_client().get("/").status_code, 302)
            create_all.assert_not_called()

    def test_init_db_command_creates_tables(self):
        with (
            patch.object(Config, "SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:"),
            patch("app.db.create_all") as create_all,
        ):
            result = create_app().test_cli_runner().invoke(args=["init-db"])
            self.assertEqual(result.exit_code, 0, result.output)
            create_all.assert_called_once()
