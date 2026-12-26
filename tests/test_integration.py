"""Tests sur la base chargée. Ignorés si PostgreSQL est absent ou si le pipeline n'a pas tourné."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from hub import base, config, rag

try:
    pret = base.lire("SELECT count(*) FROM hub.rag_chunk").iloc[0, 0] > 0 and rag.INDEX.exists()
except Exception:
    pret = False
pytestmark = pytest.mark.skipif(not pret, reason="lancer d'abord run_pipeline.py")


def test_controles_qualite():
    assert not any(base.controler().values())


def test_variables_churn_ignorent_le_futur():
    """Supprimer tout ce qui suit la date de référence ne doit changer aucune variable."""
    sql = (config.RACINE / "sql" / "04_variables_churn.sql").read_text(encoding="utf-8")
    with base.connexion() as cx, cx.cursor() as cur:
        avant = [l[:-1] for l in cur.execute(sql, {"t": "2025-06-30"}).fetchall()]  # dernière colonne = cible
        cur.execute("DELETE FROM hub.score_anomalie")
        for table, col in (("fait_transaction", "date_jour"), ("fait_situation_mensuelle", "date_situation"), ("fait_reclamation", "date_reclamation")):
            cur.execute(f"DELETE FROM hub.{table} WHERE {col} > '2025-06-30'")
        apres = [l[:-1] for l in cur.execute(sql, {"t": "2025-06-30"}).fetchall()]
        cx.rollback()
    assert len(avant) > 1000 and avant == apres


def test_reponse_citee_et_refus(monkeypatch):
    monkeypatch.setattr(config, "LLM_BASE_URL", "")
    a = rag.Assistant()
    r = a.repondre("Qui approuve un crédit de 20 millions de FCFA ?")
    assert "comité régional" in r.texte and "[1]" in r.texte and r.sources[0]["document"].startswith("02")
    assert a.repondre("Quel est le cours du Bitcoin aujourd'hui ?").refus


@pytest.mark.parametrize("sortie, accepte", [("Le comité régional statue [1].", True), ("Réponse sans source.", False), ("Source inventée [9].", False)])
def test_llm_et_verification_des_citations(monkeypatch, sortie, accepte):
    """Faux serveur compatible OpenAI : une réponse sans citation valide est écartée."""
    class Serveur(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": sortie}}]}).encode())

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), Serveur)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "LLM_BASE_URL", f"http://127.0.0.1:{s.server_port}")
    monkeypatch.setattr(config, "LLM_MODELE", "test")
    r = rag.Assistant().repondre("Qui approuve un crédit de 20 millions de FCFA ?")
    s.shutdown()
    assert (r.mode == "LLM") == accepte and r.sources
