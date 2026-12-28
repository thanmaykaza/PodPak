import logging
from pathlib import Path

import pytest

from podpak.config import Settings
from podpak.pipeline import RAGPipeline

CORPUS = Path(__file__).resolve().parents[1] / "data" / "corpus"


@pytest.fixture(autouse=True)
def quiet_logs():
    logging.disable(logging.CRITICAL)
    yield
    logging.disable(logging.NOTSET)


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=CORPUS, index_dir=tmp_path / "index", _env_file=None)


@pytest.fixture
def pipeline(settings):
    rag = RAGPipeline(settings)
    rag.build_from_dir()
    return rag
