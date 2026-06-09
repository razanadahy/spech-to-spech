"""
Module LLM - Client Ollama avec streaming
Gère le persona, le prompt système et la génération de réponses courtes
"""

import requests
import json
import logging
from typing import List, Dict, Generator, Optional

logger = logging.getLogger(__name__)


class LLMClient:
    """Client pour communiquer avec Ollama en mode streaming"""

    def __init__(
        self,
        model_name: str,
        persona: str,
        scenario: str,
        target_language: str,
        max_sentences: int = 2,
        ollama_url: str = "http://localhost:11434"
    ):
        """
        Initialise le client LLM

        Args:
            model_name: Nom du modèle Ollama (ex: qwen2.5:3b)
            persona: Description du personnage à jouer
            scenario: Description du scénario
            target_language: Langue cible pour les réponses
            max_sentences: Nombre maximum de phrases par réponse
            ollama_url: URL de l'API Ollama
        """
        self.model_name = model_name
        self.persona = persona
        self.scenario = scenario
        self.target_language = target_language
        self.max_sentences = max_sentences
        self.ollama_url = ollama_url
        self.conversation_history: List[Dict[str, str]] = []

        logger.info(f"Client LLM initialisé - modèle: {model_name}")

    def _build_system_prompt(self) -> str:
        """Construit le prompt système avec les instructions de persona et de concision"""
        return f"""Tu es {self.persona}.

Contexte: {self.scenario}

RÈGLES STRICTES:
- Réponds UNIQUEMENT en {self.target_language}
- Maximum {self.max_sentences} phrases courtes par réponse
- Reste dans ton personnage
- Ton naturel et conversationnel (pas de listes, pas de markdown)
- Réponses fluides et orales, comme dans une vraie conversation

Sois concis et direct."""

    def generate_response(self, user_message: str) -> Generator[str, None, None]:
        """
        Génère une réponse en streaming

        Args:
            user_message: Message de l'utilisateur

        Yields:
            Morceaux de texte au fur et à mesure de la génération
        """
        # Ajouter le message utilisateur à l'historique
        self.conversation_history.append({
            "role": "user",
            "content": user_message
        })

        # Construire les messages pour l'API
        messages = [
            {"role": "system", "content": self._build_system_prompt()}
        ]
        messages.extend(self.conversation_history)

        # Payload pour Ollama
        payload = {
            "model": self.model_name,
            "messages": messages,
            "stream": True,
            "options": {
                "num_predict": 100,  # Limite de tokens pour forcer la concision
                "temperature": 0.7,
                "top_p": 0.9
            }
        }

        try:
            response = requests.post(
                f"{self.ollama_url}/api/chat",
                json=payload,
                stream=True,
                timeout=60
            )
            response.raise_for_status()

            full_response = ""

            for line in response.iter_lines():
                if line:
                    try:
                        data = json.loads(line)
                        if "message" in data and "content" in data["message"]:
                            chunk = data["message"]["content"]
                            full_response += chunk
                            yield chunk

                        # Si la réponse est terminée
                        if data.get("done", False):
                            break

                    except json.JSONDecodeError:
                        continue

            # Ajouter la réponse complète à l'historique
            if full_response:
                self.conversation_history.append({
                    "role": "assistant",
                    "content": full_response.strip()
                })
                logger.debug(f"Réponse LLM: {full_response.strip()}")

        except requests.exceptions.ConnectionError:
            error_msg = "Erreur: Impossible de se connecter à Ollama. Vérifiez qu'Ollama est lancé (ollama serve)."
            logger.error(error_msg)
            yield error_msg

        except requests.exceptions.RequestException as e:
            error_msg = f"Erreur lors de la requête à Ollama: {e}"
            logger.error(error_msg)
            yield error_msg

    def generate_correction(self, user_text: str, explanation_language: str) -> Dict:
        """
        Génère une analyse des erreurs pour un texte utilisateur

        Args:
            user_text: Texte de l'utilisateur à analyser
            explanation_language: Langue pour les explications

        Returns:
            Dictionnaire avec erreurs et suggestions
        """
        correction_prompt = f"""Analyse ce texte en {self.target_language} et identifie les erreurs:

"{user_text}"

Réponds UNIQUEMENT en JSON valide avec cette structure exacte:
{{
  "erreurs": ["description de l'erreur 1", "description de l'erreur 2"],
  "suggestions": ["suggestion d'amélioration 1", "suggestion 2"]
}}

Explique en {explanation_language}. Si pas d'erreur, renvoie des listes vides."""

        messages = [
            {"role": "system", "content": f"Tu es un correcteur expert en {self.target_language}."},
            {"role": "user", "content": correction_prompt}
        ]

        payload = {
            "model": self.model_name,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": 0.3
            }
        }

        try:
            response = requests.post(
                f"{self.ollama_url}/api/chat",
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            data = response.json()

            content = data.get("message", {}).get("content", "")

            # Extraire le JSON de la réponse
            try:
                # Chercher le JSON dans la réponse
                start = content.find("{")
                end = content.rfind("}") + 1
                if start != -1 and end > start:
                    json_str = content[start:end]
                    return json.loads(json_str)
                else:
                    return {"erreurs": [], "suggestions": []}
            except json.JSONDecodeError:
                logger.warning("Impossible de parser la correction JSON")
                return {"erreurs": [], "suggestions": []}

        except Exception as e:
            logger.error(f"Erreur lors de la génération de correction: {e}")
            return {"erreurs": [], "suggestions": []}

    def get_conversation_history(self) -> List[Dict[str, str]]:
        """Retourne l'historique de conversation"""
        return self.conversation_history

    def clear_history(self):
        """Efface l'historique de conversation"""
        self.conversation_history.clear()
        logger.info("Historique de conversation effacé")


def test_llm():
    """Test simple du client LLM"""
    print("Test du client LLM Ollama")
    print("=" * 50)

    client = LLMClient(
        model_name="qwen2.5:3b",
        persona="Un serveur sympathique dans un café parisien",
        scenario="L'utilisateur entre et veut commander",
        target_language="français",
        max_sentences=2
    )

    # Test 1: Réponse en streaming
    print("\nUtilisateur: Bonjour, je voudrais un café s'il vous plaît.")
    print("Assistant: ", end="", flush=True)

    for chunk in client.generate_response("Bonjour, je voudrais un café s'il vous plaît."):
        print(chunk, end="", flush=True)

    print("\n")

    # Test 2: Suite de conversation
    print("Utilisateur: Vous avez des croissants ?")
    print("Assistant: ", end="", flush=True)

    for chunk in client.generate_response("Vous avez des croissants ?"):
        print(chunk, end="", flush=True)

    print("\n")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_llm()
