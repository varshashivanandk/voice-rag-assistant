# Sample document seeding

import logging
import os

import vector_store
from config import BASE_DIR

log = logging.getLogger(__name__)
SAMPLE_DIR = os.path.join(BASE_DIR, "sample_docs")
state = {"running": False, "loaded": 0}


def seed_if_empty(ingest_file):
    """Ingest every file under sample_docs/<domain>/ when the knowledge base has no chunks."""
    if vector_store.count() > 0 or not os.path.isdir(SAMPLE_DIR):
        return 0
    state["running"] = True
    try:
        for domain in sorted(os.listdir(SAMPLE_DIR)):
            folder = os.path.join(SAMPLE_DIR, domain)
            for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
                with open(os.path.join(folder, name), "rb") as f:
                    ingest_file(name, f.read(), domain)
                state["loaded"] += 1
        log.info("Loaded %d sample documents", state["loaded"])
    except Exception:
        log.exception("Seeding sample documents failed")
    finally:
        state["running"] = False
    return state["loaded"]
