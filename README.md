# RAG Assistant – Assistant de révision sur supports de cours 

## Contexte et objectif
Problème métier, utilisateurs cibles, valeur apportée.

## Démo
GIF / lien vers la démo en ligne.

## Architecture
Schéma : ingestion → chunking → embeddings → vector store → retrieval → LLM → réponse + sources.

## Stack technique
Python 3.11, [LLM], [modèle d'embeddings], [vector store], FastAPI, Streamlit, Docker.

## Installation
git clone ... / création de l'environnement / copie de .env.example

## Utilisation
1. Ingestion : `python -m src.ingestion --path data/raw`
   Indexation : `python -m src.indexing --reset` (test : `python -m src.indexing --query "Qu'est-ce que le RGPD ?"`)
   Recherche : `python -m src.retrieval "Rôle du DHCP ?" --mode hybrid` (modes : vector, bm25, hybrid)
   Évaluation du retrieval : `python -m eval.run_eval --details`
2. Lancer l'API : `uvicorn src.api.main:app`
3. Lancer l'interface : `streamlit run app/main.py`

## Évaluation
Méthodologie, jeu de test, tableau de résultats (avant/après amélioration).

## Choix techniques et compromis
Pourquoi ce chunking, ce modèle, ce vector store.

## Sécurité et confidentialité
Gestion des secrets, données, prompt injection.

## Limites connues et pistes d'amélioration

## Licence
