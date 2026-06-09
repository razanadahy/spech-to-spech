"""
Module de suivi du vocabulaire - Enregistre les mots/expressions difficiles
Permet de réviser le vocabulaire qui pose problème
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Set
from collections import Counter

logger = logging.getLogger(__name__)


class VocabTracker:
    """Système de suivi du vocabulaire difficile"""

    def __init__(self, vocab_file: str = "data/vocab_tracker.json"):
        """
        Initialise le tracker de vocabulaire

        Args:
            vocab_file: Chemin du fichier JSON pour stocker le vocabulaire
        """
        self.vocab_file = Path(vocab_file)
        self.vocab_file.parent.mkdir(parents=True, exist_ok=True)

        self.vocab_data: Dict[str, Dict] = {}
        self.current_session_words: List[str] = []

        self._load_vocab()

        logger.info("Tracker de vocabulaire initialisé")

    def _load_vocab(self):
        """Charge le vocabulaire depuis le fichier"""
        if self.vocab_file.exists():
            try:
                with open(self.vocab_file, 'r', encoding='utf-8') as f:
                    self.vocab_data = json.load(f)
                logger.debug(f"Vocabulaire chargé: {len(self.vocab_data)} mots")
            except Exception as e:
                logger.error(f"Erreur lors du chargement du vocabulaire: {e}")
                self.vocab_data = {}

    def _save_vocab(self):
        """Sauvegarde le vocabulaire dans le fichier"""
        try:
            with open(self.vocab_file, 'w', encoding='utf-8') as f:
                json.dump(self.vocab_data, f, ensure_ascii=False, indent=2)
            logger.debug("Vocabulaire sauvegardé")
        except Exception as e:
            logger.error(f"Erreur lors de la sauvegarde du vocabulaire: {e}")

    def add_word(self, word: str, context: str = "", difficulty_reason: str = ""):
        """
        Ajoute un mot/expression au tracker

        Args:
            word: Mot ou expression à suivre
            context: Contexte dans lequel le mot a été utilisé
            difficulty_reason: Raison pour laquelle ce mot pose problème
        """
        word = word.strip().lower()

        if not word:
            return

        # Ajouter à la session courante
        self.current_session_words.append(word)

        # Créer ou mettre à jour l'entrée
        if word not in self.vocab_data:
            self.vocab_data[word] = {
                "word": word,
                "first_seen": datetime.now().isoformat(),
                "occurrences": [],
                "contexts": [],
                "difficulty_reasons": []
            }

        # Ajouter l'occurrence
        self.vocab_data[word]["occurrences"].append({
            "date": datetime.now().isoformat(),
            "context": context
        })

        # Ajouter le contexte s'il est nouveau
        if context and context not in self.vocab_data[word]["contexts"]:
            self.vocab_data[word]["contexts"].append(context)

        # Ajouter la raison s'il est nouvelle
        if difficulty_reason and difficulty_reason not in self.vocab_data[word]["difficulty_reasons"]:
            self.vocab_data[word]["difficulty_reasons"].append(difficulty_reason)

        self._save_vocab()
        logger.debug(f"Mot ajouté: {word}")

    def add_words_from_correction(self, correction: Dict, user_text: str):
        """
        Extrait et ajoute les mots difficiles depuis une correction

        Args:
            correction: Dictionnaire de correction du LLM
            user_text: Texte utilisateur original
        """
        erreurs = correction.get("erreurs", [])

        for erreur in erreurs:
            # Essayer d'extraire le mot problématique
            # C'est une heuristique simple, on pourrait améliorer
            if isinstance(erreur, str):
                # Chercher des mots entre guillemets
                import re
                words = re.findall(r'"([^"]+)"', erreur)
                for word in words:
                    self.add_word(
                        word=word,
                        context=user_text,
                        difficulty_reason=erreur
                    )

    def get_most_difficult_words(self, limit: int = 10) -> List[Dict]:
        """
        Retourne les mots les plus difficiles (les plus fréquents)

        Args:
            limit: Nombre maximum de mots à retourner

        Returns:
            Liste de dictionnaires avec les mots et leurs statistiques
        """
        # Trier par nombre d'occurrences
        sorted_words = sorted(
            self.vocab_data.values(),
            key=lambda x: len(x["occurrences"]),
            reverse=True
        )

        return sorted_words[:limit]

    def get_recent_words(self, days: int = 7) -> List[Dict]:
        """
        Retourne les mots vus récemment

        Args:
            days: Nombre de jours à considérer

        Returns:
            Liste de mots vus dans les N derniers jours
        """
        from datetime import timedelta

        cutoff_date = datetime.now() - timedelta(days=days)
        recent_words = []

        for word_data in self.vocab_data.values():
            last_occurrence = word_data["occurrences"][-1]
            last_date = datetime.fromisoformat(last_occurrence["date"])

            if last_date >= cutoff_date:
                recent_words.append(word_data)

        # Trier par date (plus récent d'abord)
        recent_words.sort(
            key=lambda x: x["occurrences"][-1]["date"],
            reverse=True
        )

        return recent_words

    def get_session_summary(self) -> Dict:
        """
        Retourne un résumé des mots de la session courante

        Returns:
            Dictionnaire avec statistiques de la session
        """
        if not self.current_session_words:
            return {
                "total_words": 0,
                "unique_words": 0,
                "most_frequent": []
            }

        # Compter les occurrences
        word_counts = Counter(self.current_session_words)

        return {
            "total_words": len(self.current_session_words),
            "unique_words": len(word_counts),
            "most_frequent": word_counts.most_common(5)
        }

    def print_difficult_words(self, limit: int = 10):
        """
        Affiche les mots les plus difficiles

        Args:
            limit: Nombre de mots à afficher
        """
        words = self.get_most_difficult_words(limit)

        if not words:
            print("\n📚 Aucun mot difficile enregistré pour le moment.")
            return

        print(f"\n📚 Mots/expressions les plus difficiles (top {min(limit, len(words))}):")
        print("=" * 60)

        for i, word_data in enumerate(words, 1):
            word = word_data["word"]
            occurrences = len(word_data["occurrences"])

            print(f"\n{i}. {word} (vu {occurrences} fois)")

            # Afficher les raisons
            if word_data["difficulty_reasons"]:
                print(f"   Difficultés:")
                for reason in word_data["difficulty_reasons"][:2]:  # Max 2 raisons
                    print(f"   • {reason}")

            # Afficher un contexte
            if word_data["contexts"]:
                print(f"   Contexte: \"{word_data['contexts'][0]}\"")

        print("=" * 60)

    def clear_session(self):
        """Efface les mots de la session courante"""
        self.current_session_words.clear()
        logger.debug("Mots de session effacés")


def test_vocab_tracker():
    """Test du tracker de vocabulaire"""
    print("Test du tracker de vocabulaire")

    tracker = VocabTracker("data/test_vocab.json")

    # Ajouter quelques mots
    tracker.add_word("conditionnel", "J'utiliserais ce temps", "Conjugaison difficile")
    tracker.add_word("subjonctif", "Il faut que je sache", "Temps compliqué")
    tracker.add_word("conditionnel", "Je voudrais un café", "Encore une erreur")

    # Afficher les mots difficiles
    tracker.print_difficult_words()

    # Résumé de session
    summary = tracker.get_session_summary()
    print(f"\nRésumé session: {summary}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_vocab_tracker()
