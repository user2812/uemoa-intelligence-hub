"""Exécute tout le projet : python run_pipeline.py"""
import sys
import time

from hub import anomalies, base, churn, generation, nettoyage, rag

ETAPES = [
    ("Génération des données synthétiques", generation.executer),
    ("Nettoyage", nettoyage.executer),
    ("Chargement PostgreSQL", base.charger),
    ("Contrôles qualité", base.controler),
    ("Analyses SQL", base.analyser),
    ("Churn", churn.executer),
    ("Détection d'anomalies", anomalies.executer),
    ("Assistant documentaire", rag.executer),
    ("Exports Power BI", base.exporter_powerbi),
]

if __name__ == "__main__":
    for i, (nom, etape) in enumerate(ETAPES, 1):
        debut = time.time()
        try:
            etape()
        except Exception as e:
            print(f"[{i}/{len(ETAPES)}] {nom} : ÉCHEC\n    {e}")
            if "connect" in str(e).lower():
                print("    PostgreSQL est-il démarré ? Voir README, section Installation.")
            sys.exit(1)
        print(f"[{i}/{len(ETAPES)}] {nom} : OK ({time.time() - debut:.1f} s)")
    print("\nTerminé. Lancer l'application : streamlit run app.py")
