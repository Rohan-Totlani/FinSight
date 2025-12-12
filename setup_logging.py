"""Simple logging setup used by the app and tests."""
import logging


def configure_logging():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


configure_logging()
