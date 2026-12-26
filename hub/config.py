"""Configuration commune. Les secrets passent par les variables d'environnement."""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def _charger_env(fichier=RACINE / ".env"):
    """Lit un fichier .env simple (CLE=valeur) sans écraser l'environnement."""
    if fichier.exists():
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                cle, valeur = ligne.split("=", 1)
                os.environ.setdefault(cle.strip(), valeur.strip())


_charger_env()

GRAINE = 42
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://hub:hub@127.0.0.1:5432/uemoa_hub")

BRUT = RACINE / "data" / "brut"
PROPRE = RACINE / "data" / "propre"
RAPPORTS = RACINE / "reports"
DOCUMENTS = RACINE / "documents"
POWERBI = RACINE / "powerbi" / "data"
for dossier in (BRUT, PROPRE, RAPPORTS, POWERBI):
    dossier.mkdir(parents=True, exist_ok=True)

# RAG : "lsa" (local, sans téléchargement) ou "sentence-transformers"
EMBEDDINGS = os.getenv("EMBEDDINGS", "lsa")
EMBEDDINGS_MODELE = os.getenv("EMBEDDINGS_MODELE", "intfloat/multilingual-e5-small")
# LLM facultatif : toute API compatible OpenAI (OpenAI, Mistral, Ollama...)
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODELE = os.getenv("LLM_MODELE", "")
