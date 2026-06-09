"""
Module de correction - Analyse des erreurs et génération de bilans
Utilise le LLM pour identifier les erreurs de langue et proposer des améliorations
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict
from llm import LLMClient

logger = logging.getLogger(__name__)


class CorrectionEngine:
    """Moteur d'analyse et de correction des erreurs de langue"""

    def __init__(
        self,
        llm_client: LLMClient,
        explanation_language: str,
        sessions_dir: str = "data/sessions"
    ):
        """
        Initialise le moteur de correction

        Args:
            llm_client: Client LLM pour l'analyse
            explanation_language: Langue pour les explications
            sessions_dir: Répertoire pour sauvegarder les bilans
        """
        self.llm_client = llm_client
        self.explanation_language = explanation_language
        self.sessions_dir = Path(sessions_dir)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

        self.current_session_errors: List[Dict] = []

        logger.info("Moteur de correction initialisé")

    def analyze_turn(self, user_text: str) -> Dict:
        """
        Analyse un tour de parole utilisateur et identifie les erreurs

        Args:
            user_text: Texte dit par l'utilisateur

        Returns:
            Dictionnaire avec erreurs et suggestions
        """
        if not user_text.strip():
            return {"erreurs": [], "suggestions": []}

        logger.debug(f"Analyse de: '{user_text}'")

        correction = self.llm_client.generate_correction(
            user_text,
            self.explanation_language
        )

        # Ajouter à l'historique de la session
        if correction.get("erreurs") or correction.get("suggestions"):
            self.current_session_errors.append({
                "text": user_text,
                "timestamp": datetime.now().isoformat(),
                "correction": correction
            })

        return correction

    def generate_session_report(self, conversation_history: List[Dict[str, str]]) -> Dict:
        """
        Génère un bilan complet de la session avec les erreurs récurrentes

        Args:
            conversation_history: Historique complet de la conversation

        Returns:
            Dictionnaire avec le bilan de session
        """
        logger.info("Génération du bilan de session...")

        # Extraire tous les messages utilisateur
        user_messages = [
            msg["content"]
            for msg in conversation_history
            if msg["role"] == "user"
        ]

        if not user_messages:
            return {
                "erreurs_recurrentes": [],
                "expressions_ameliorees": [],
                "statistiques": {
                    "nombre_tours": 0,
                    "nombre_erreurs": 0
                }
            }

        # Construire un prompt pour le bilan global
        all_user_text = "\n".join([f"- {msg}" for msg in user_messages])

        bilan_prompt = f"""Analyse cette conversation complète en {self.llm_client.target_language} et génère un bilan d'apprentissage.

Messages de l'apprenant:
{all_user_text}

Réponds UNIQUEMENT en JSON valide avec cette structure exacte:
{{
  "erreurs_recurrentes": [
    {{"erreur": "description de l'erreur", "frequence": "souvent|parfois", "exemple": "exemple de l'erreur"}},
    ...
  ],
  "expressions_ameliorees": [
    {{"original": "phrase de l'apprenant", "ameliore": "version plus naturelle", "explication": "pourquoi c'est mieux"}},
    ...
  ],
  "points_forts": ["point fort 1", "point fort 2"],
  "recommandations": ["recommandation 1", "recommandation 2"]
}}

Donne 3-5 éléments par catégorie maximum. Explique en {self.explanation_language}."""

        try:
            # Générer le bilan avec le LLM
            from llm import LLMClient
            import requests

            messages = [
                {"role": "system", "content": f"Tu es un professeur expert en {self.llm_client.target_language}."},
                {"role": "user", "content": bilan_prompt}
            ]

            payload = {
                "model": self.llm_client.model_name,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 500
                }
            }

            response = requests.post(
                f"{self.llm_client.ollama_url}/api/chat",
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            data = response.json()

            content = data.get("message", {}).get("content", "")

            # Extraire le JSON
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                json_str = content[start:end]
                bilan = json.loads(json_str)

                # Ajouter les statistiques
                bilan["statistiques"] = {
                    "nombre_tours": len(user_messages),
                    "nombre_erreurs": len(self.current_session_errors),
                    "date": datetime.now().isoformat()
                }

                return bilan
            else:
                logger.warning("Impossible d'extraire le JSON du bilan")
                return self._generate_fallback_report(user_messages)

        except Exception as e:
            logger.error(f"Erreur lors de la génération du bilan: {e}")
            return self._generate_fallback_report(user_messages)

    def _generate_fallback_report(self, user_messages: List[str]) -> Dict:
        """Génère un bilan minimal en cas d'erreur"""
        return {
            "erreurs_recurrentes": [],
            "expressions_ameliorees": [],
            "points_forts": ["Vous avez pratiqué la conversation"],
            "recommandations": ["Continuez à pratiquer régulièrement"],
            "statistiques": {
                "nombre_tours": len(user_messages),
                "nombre_erreurs": len(self.current_session_errors),
                "date": datetime.now().isoformat()
            }
        }

    def save_session(self, report: Dict, conversation_history: List[Dict[str, str]]):
        """
        Sauvegarde le bilan de session dans un fichier JSON

        Args:
            report: Bilan de session
            conversation_history: Historique de conversation
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = self.sessions_dir / f"session_{timestamp}.json"

        session_data = {
            "date": datetime.now().isoformat(),
            "conversation": conversation_history,
            "bilan": report,
            "erreurs_detail": self.current_session_errors
        }

        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(session_data, f, ensure_ascii=False, indent=2)

            logger.info(f"Session sauvegardée: {filename}")
            print(f"\n📝 Bilan sauvegardé dans: {filename}")

        except Exception as e:
            logger.error(f"Erreur lors de la sauvegarde de la session: {e}")

    def print_report(self, report: Dict):
        """
        Affiche le bilan de manière formatée

        Args:
            report: Bilan de session
        """
        print("\n" + "=" * 60)
        print("📊 BILAN DE SESSION")
        print("=" * 60)

        # Statistiques
        stats = report.get("statistiques", {})
        print(f"\n📈 Statistiques:")
        print(f"  • Tours de conversation: {stats.get('nombre_tours', 0)}")
        print(f"  • Erreurs détectées: {stats.get('nombre_erreurs', 0)}")

        # Erreurs récurrentes
        erreurs = report.get("erreurs_recurrentes", [])
        if erreurs:
            print(f"\n❌ Erreurs récurrentes ({len(erreurs)}):")
            for i, err in enumerate(erreurs, 1):
                print(f"\n  {i}. {err.get('erreur', '')}")
                if err.get('exemple'):
                    print(f"     Exemple: \"{err.get('exemple')}\"")
                if err.get('frequence'):
                    print(f"     Fréquence: {err.get('frequence')}")

        # Expressions améliorées
        expressions = report.get("expressions_ameliorees", [])
        if expressions:
            print(f"\n✨ Expressions à améliorer ({len(expressions)}):")
            for i, expr in enumerate(expressions, 1):
                print(f"\n  {i}. Vous avez dit: \"{expr.get('original', '')}\"")
                print(f"     Mieux: \"{expr.get('ameliore', '')}\"")
                if expr.get('explication'):
                    print(f"     → {expr.get('explication')}")

        # Points forts
        points_forts = report.get("points_forts", [])
        if points_forts:
            print(f"\n💪 Points forts:")
            for point in points_forts:
                print(f"  • {point}")

        # Recommandations
        reco = report.get("recommandations", [])
        if reco:
            print(f"\n💡 Recommandations:")
            for r in reco:
                print(f"  • {r}")

        print("\n" + "=" * 60)

    def clear_session(self):
        """Efface les erreurs de la session courante"""
        self.current_session_errors.clear()
        logger.debug("Session effacée")


if __name__ == "__main__":
    # Test basique
    logging.basicConfig(level=logging.INFO)
    print("Module de correction chargé avec succès")
