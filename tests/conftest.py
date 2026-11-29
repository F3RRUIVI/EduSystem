"""Select a disposable SQLite database before test modules are collected."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def pytest_configure(config):
    if 'models' in sys.modules:
        raise RuntimeError('models was imported before test database setup')
    config._edu_old_db_url = os.environ.get('DATABASE_URL')
    config._edu_test_dir = TemporaryDirectory(prefix='edusystem-tests-')
    os.environ['DATABASE_URL'] = 'sqlite:///' + str(
        Path(config._edu_test_dir.name) / 'test.db'
    )


def pytest_unconfigure(config):
    directory = getattr(config, '_edu_test_dir', None)
    if directory is None:
        return
    try:
        models = sys.modules.get('models')
        if models is not None:
            models.engine.dispose()
        directory.cleanup()
    finally:
        old = config._edu_old_db_url
        if old is None:
            os.environ.pop('DATABASE_URL', None)
        else:
            os.environ['DATABASE_URL'] = old
