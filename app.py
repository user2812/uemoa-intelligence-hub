"""Application de démonstration : streamlit run app.py"""
import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from hub.base import lire
from hub.config import LLM_BASE_URL, LLM_MODELE, RAPPORTS

BLEU, ORANGE, GRIS, ENCRE = "#257de0", "#f47230", "#e6e6e6", "#191919"
st.set_page_config(page_title="UEMOA Intelligence Hub", page_icon=":material/monitoring:", layout="wide")
charger = st.cache_data(ttl=600)(lire)


def rapport(nom):
    return json.loads((RAPPORTS / f"{nom}.json").read_text(encoding="utf-8"))


def fr(x, d=0, suffixe=""):
    """Format français : 1 234,5"""
    if x is None or pd.isna(x):
        return "n. d."
    return f"{x:,.{d}f}".replace(",", "\u202f").replace(".", ",") + suffixe


def figure(titre, hauteur=300):
    f = go.Figure()
    f.update_layout(title=dict(text=titre, font=dict(size=15, color=ENCRE), x=0), height=hauteur, margin=dict(l=8, r=8, t=66, b=8),
                    plot_bgcolor="white", paper_bgcolor="white", font=dict(color="#666666", size=12), separators=", ",
                    legend=dict(orientation="h", y=1.14, x=0), hovermode="x unified", bargap=.35)
    f.update_xaxes(showgrid=False, linecolor=GRIS, tickformat="%m/%Y")
    f.update_yaxes(gridcolor="#f0f0f0", zeroline=False)
    return f


def barres(titre, etiquettes, valeurs, decimales, unite="", hauteur=300):
    f = figure(titre, hauteur)
    f.add_bar(x=valeurs, y=etiquettes, orientation="h", marker=dict(color=BLEU, cornerradius=4), text=[fr(v, decimales, unite) for v in valeurs],
              textposition="outside", cliponaxis=False, hovertemplate="%{y} : %{text}<extra></extra>")
    f.update_layout(hovermode="closest")
    f.update_xaxes(visible=False, range=[0, max(valeurs) * 1.18])
    f.update_yaxes(autorange="reversed", showgrid=False)
    return f


def tracer(colonne, f):
    colonne.plotly_chart(f, width="stretch", config={"displayModeBar": False})


def entete(titre, texte):
    st.title(titre)
    st.caption(f"{texte} Données entièrement synthétiques, sans lien avec une institution réelle.")


def pilotage():
    entete("Pilotage", "Activité et risque du réseau fictif.")
    pays_liste = charger("SELECT DISTINCT pays FROM hub.dim_agence ORDER BY 1").pays.tolist()
    a, b = st.columns(2)
    pays = a.multiselect("Pays", pays_liste, placeholder="Tous les pays") or pays_liste
    segments = ["Particulier", "Professionnel", "PME"]
    segment = b.multiselect("Segment", segments, placeholder="Tous les segments") or segments
    p = {"pays": pays, "segment": segment}
    filtre = "FROM hub.{} f JOIN hub.dim_client c USING (client_id) JOIN hub.dim_agence a USING (agence_id) {} WHERE a.pays = ANY(%(pays)s) AND c.segment = ANY(%(segment)s)"
    s = charger("SELECT f.date_situation AS mois, count(*) AS clients, sum(solde_depots) / 1e9 AS depots, sum(encours_credit) / 1e9 AS credits, "
                "100 * coalesce(sum(encours_credit) FILTER (WHERE jours_retard > 90), 0) / nullif(sum(encours_credit), 0) AS retard "
                + filtre.format("fait_situation_mensuelle", "") + " GROUP BY 1 ORDER BY 1", p)
    t = charger("SELECT date_trunc('month', f.date_jour)::date AS mois, sum(commission) / 1e6 AS commissions "
                + filtre.format("fait_transaction", "") + " GROUP BY 1 ORDER BY 1", p)
    if s.empty or t.empty:
        st.info("Aucune donnée pour cette sélection.")
        return
    fin, an = s.iloc[-1], s.iloc[-13] if len(s) > 12 else s.iloc[0]
    com, com_n1 = t.commissions[-12:].sum(), t.commissions[-24:-12].sum()
    evol = lambda x, y: fr(100 * (x / y - 1), 1, " % sur un an") if y else None
    k = st.columns(5)
    k[0].metric("Dépôts (Md FCFA)", fr(fin.depots, 1), evol(fin.depots, an.depots), border=True)
    k[1].metric("Crédits (Md FCFA)", fr(fin.credits, 1), evol(fin.credits, an.credits), border=True)
    k[2].metric("Retard > 90 jours", fr(fin.retard, 1, " %"), fr(fin.retard - an.retard, 1, " pt sur un an"), delta_color="inverse", border=True)
    k[3].metric("Clients actifs", fr(fin.clients), evol(fin.clients, an.clients), border=True)
    k[4].metric("Commissions (M FCFA)", fr(com, 1), evol(com, com_n1), border=True)

    g, d = st.columns(2)
    f = figure("Dépôts et crédits (milliards de FCFA)")
    for nom, col, couleur in (("Dépôts", "depots", BLEU), ("Crédits", "credits", ORANGE)):
        f.add_scatter(x=s.mois, y=s[col], name=nom, mode="lines", line=dict(color=couleur, width=2), hovertemplate="%{y:.1f}")
    f.update_yaxes(rangemode="tozero")
    tracer(g, f)
    f = figure("Part des crédits en retard de plus de 90 jours (%)")
    f.add_scatter(x=s.mois, y=s.retard, mode="lines", line=dict(color=BLEU, width=2), hovertemplate="%{y:.1f} %<extra></extra>")
    f.update_yaxes(rangemode="tozero")
    tracer(d, f)
    g, d = st.columns(2)
    x = charger("SELECT a.pays, sum(solde_depots) / 1e9 AS v " + filtre.format("fait_situation_mensuelle", "")
                + " AND f.date_situation = '2025-12-31' GROUP BY 1 ORDER BY 2 DESC", p)
    tracer(g, barres("Dépôts par pays au 31/12/2025 (milliards de FCFA)", x.pays, x.v, 1))
    x = charger("SELECT o.operation, sum(commission) / 1e6 AS v " + filtre.format("fait_transaction", "JOIN hub.dim_operation o USING (operation_id)")
                + " AND f.date_jour >= '2025-01-01' AND o.taux_commission > 0 GROUP BY 1 ORDER BY 2 DESC", p)
    tracer(d, barres("Commissions 2025 par opération (millions de FCFA)", x.operation, x.v, 1))
    with st.expander("Voir les données mensuelles"):
        st.dataframe(s.rename(columns={"mois": "Mois", "clients": "Clients", "depots": "Dépôts (Md)", "credits": "Crédits (Md)", "retard": "Retard > 90 j (%)"}).round(2),
                     hide_index=True, width="stretch")


def churn():
    r = rapport("churn")
    m, ic = r["test_septembre_2025"][r["modele_retenu"]], r["intervalles_95_test"]
    entete("Risque de départ", "Probabilité de clôture du compte dans les 3 mois.")
    k = st.columns(4)
    k[0].metric("ROC AUC", fr(m["roc_auc"], 2), help="0,5 = hasard, 1 = parfait", border=True)
    k[1].metric("Départs captés en ciblant 10 %", fr(100 * m["rappel_top10"], 0, " %"), border=True)
    k[2].metric("Gain par rapport au hasard", fr(m["lift_top10"], 1, " fois"), border=True)
    k[3].metric("Taux de départ réel", fr(100 * r["effectifs"]["test"]["taux"], 1, " %"), border=True)
    st.caption(f"Modèle retenu : {r['modele_retenu'].lower()}. Mesures sur septembre 2025, période jamais vue par le modèle. "
               f"Intervalles à 95 % : ROC AUC {fr(ic['roc_auc'][0], 2)} à {fr(ic['roc_auc'][1], 2)}, "
               f"départs captés {fr(100 * ic['rappel_top10'][0])} à {fr(100 * ic['rappel_top10'][1])} %.")
    g, d = st.columns([2, 3])
    imp = pd.Series(r["importance_shap"]).head(8)
    tracer(g, barres("Variables les plus influentes (SHAP moyen absolu)", imp.index, imp.values, 2, hauteur=420))
    x = charger("""SELECT s.rang, s.client_id, a.pays, c.segment, 100 * s.probabilite AS p, s.raison_1, s.raison_2, s.raison_3
                   FROM hub.score_churn s JOIN hub.dim_client c USING (client_id) JOIN hub.dim_agence a USING (agence_id)
                   WHERE s.cible_campagne ORDER BY s.rang""")
    x.columns = ["Rang", "Client", "Pays", "Segment", "Risque (%)", "Raison 1", "Raison 2", "Raison 3"]
    d.markdown(f"**Clients à contacter en priorité** ({len(x)} clients, soit 10 %)")
    d.dataframe(x, hide_index=True, width="stretch", height=350, column_config={"Risque (%)": st.column_config.NumberColumn(format="%.1f")})
    d.download_button("Télécharger la liste", x.to_csv(index=False).encode("utf-8-sig"), "clients_a_contacter.csv", icon=":material/download:")


def anomalies():
    r = rapport("anomalies")
    f, regle = r["isolation_forest"], r["regle_montant_seul"]
    entete("Opérations atypiques", "Détection non supervisée par Isolation Forest. Une alerte est une demande de vérification, pas une preuve de fraude.")
    k = st.columns(4)
    k[0].metric("Précision des alertes", fr(100 * f["precision"], 0, " %"), border=True)
    k[1].metric("Anomalies retrouvées", fr(100 * f["rappel"], 0, " %"), border=True)
    k[2].metric("Avec une règle simple", fr(100 * regle["rappel"], 0, " %"), help="Même budget d'alertes, seuil sur le montant seul", border=True)
    k[3].metric("Rafales repérées", fr(100 * f["rafales_reperees_au_moins_une_alerte"], 0, " %"), help="Au moins une alerte dans la série", border=True)
    st.caption(f"Test de juillet à décembre 2025 : {fr(r['operations_testees'])} opérations, dont {r['anomalies_injectees']} anomalies injectées.")
    x = charger("""SELECT f.date_operation, f.client_id, a.pays, o.operation, f.montant, f.code_pays_operation, f.canal, s.motif, s.score
                   FROM hub.score_anomalie s JOIN hub.fait_transaction f USING (transaction_id) JOIN hub.dim_operation o USING (operation_id)
                   JOIN hub.dim_client c USING (client_id) JOIN hub.dim_agence a USING (agence_id)
                   WHERE s.alerte AND f.date_jour >= '2025-07-01' ORDER BY s.score DESC""")
    x["montant"] = x.montant.map(fr)
    x.columns = ["Date", "Client", "Pays du client", "Opération", "Montant (FCFA)", "Pays de l'opération", "Canal", "Motif", "Score"]
    st.dataframe(x, hide_index=True, width="stretch", height=430, column_config={
        "Score": st.column_config.NumberColumn(format="%.3f"), "Date": st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm")})


@st.cache_resource
def assistant_rag():
    from hub.rag import Assistant
    return Assistant()


def assistant():
    entete("Assistant documentaire", "Répond à partir de 8 documents internes fictifs et cite ses sources.")
    st.caption(f"Mode actif : {'LLM ' + LLM_MODELE if LLM_BASE_URL and LLM_MODELE else 'extractif, sans LLM (les phrases sont copiées des documents)'}.")
    st.session_state.setdefault("fil", [])
    exemples = ["Qui approuve un crédit de 20 millions de FCFA ?", "Que faire en cas de soupçon de blanchiment ?", "Quel est le cours du Bitcoin aujourd'hui ?"]
    choix = None
    for c, e in zip(st.columns(3), exemples):
        if c.button(e, width="stretch"):
            choix = e
    question = st.chat_input("Posez une question sur les procédures") or choix
    if question:
        st.session_state.fil.append((question, assistant_rag().repondre(question)))
    for q, r in st.session_state.fil:
        st.chat_message("user").write(q)
        with st.chat_message("assistant"):
            st.write(r.texte)
            for i, s in enumerate(r.sources, 1):
                with st.expander(f"[{i}] {s['titre']}, section {s['section']}"):
                    st.write(s["contenu"])


def qualite():
    entete("Qualité des données", "Traçabilité du nettoyage et des contrôles.")
    n, c = rapport("nettoyage"), rapport("controles_qualite")
    g, d = st.columns(2)
    libelles = {"lignes_recues": "Lignes reçues", "doublons_supprimes": "Doublons supprimés", "dates_format_francais_converties": "Dates au format français converties",
                "codes_pays_normalises": "Codes pays normalisés", "canaux_manquants": "Canaux manquants signalés", "montants_negatifs_corriges": "Montants négatifs corrigés",
                "lignes_rejetees": "Lignes rejetées (client inconnu)", "lignes_conservees": "Lignes conservées", "segments_normalises": "Segments normalisés",
                "revenus_imputes_mediane_segment": "Revenus imputés (médiane du segment)"}
    lignes = [(libelles.get(k, k), fr(v)) for bloc in n.values() for k, v in bloc.items()]
    g.markdown("**Corrections appliquées**")
    g.dataframe(pd.DataFrame(lignes, columns=["Étape", "Lignes"]), hide_index=True, width="stretch", height=390)
    d.markdown("**Contrôles SQL après chargement**")
    d.dataframe(pd.DataFrame([(k, v, "Conforme" if v == 0 else "À corriger") for k, v in c.items()], columns=["Contrôle", "Écarts", "Statut"]),
                hide_index=True, width="stretch")


pages = [st.Page(pilotage, title="Pilotage", icon=":material/monitoring:", default=True), st.Page(churn, title="Risque de départ", icon=":material/person_remove:"),
         st.Page(anomalies, title="Opérations atypiques", icon=":material/search_insights:"), st.Page(assistant, title="Assistant documentaire", icon=":material/library_books:"),
         st.Page(qualite, title="Qualité des données", icon=":material/fact_check:")]
st.navigation(pages).run()
