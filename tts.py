"""
Module TTS (Text-to-Speech) utilisant Piper
Synthèse vocale temps réel optimisée CPU
"""

import os
import subprocess
import json
import logging
from pathlib import Path
from typing import Optional
import numpy as np
import sounddevice as sd

logger = logging.getLogger(__name__)


class TTSEngine:
    """Moteur de synthèse vocale avec Piper"""

    # Mapping des codes langue vers les voix Piper recommandées
    VOICE_MODELS = {
        "fr": {
            "name": "fr_FR-siwis-medium",
            "url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/siwis/medium/fr_FR-siwis-medium.onnx",
            "config_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/siwis/medium/fr_FR-siwis-medium.onnx.json"
        },
        "en": {
            "name": "en_US-lessac-medium",
            "url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx",
            "config_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json"
        },
        "es": {
            "name": "es_ES-sharvard-medium",
            "url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/es/es_ES/sharvard/medium/es_ES-sharvard-medium.onnx",
            "config_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/es/es_ES/sharvard/medium/es_ES-sharvard-medium.onnx.json"
        }
    }

    def __init__(self, language: str = "fr", voices_dir: str = "data/voices"):
        """
        Initialise le moteur TTS

        Args:
            language: Code langue (fr, en, es)
            voices_dir: Répertoire pour stocker les voix
        """
        self.language = language
        self.voices_dir = Path(voices_dir)
        self.voices_dir.mkdir(parents=True, exist_ok=True)

        if language not in self.VOICE_MODELS:
            logger.warning(f"Langue {language} non supportée, utilisation du français par défaut")
            self.language = "fr"

        self.voice_info = self.VOICE_MODELS[self.language]
        self.model_path = self.voices_dir / f"{self.voice_info['name']}.onnx"
        self.config_path = self.voices_dir / f"{self.voice_info['name']}.onnx.json"

        logger.info(f"Moteur TTS initialisé - langue: {language}")

    def download_voice_if_needed(self):
        """Télécharge la voix si elle n'est pas déjà présente"""
        if self.model_path.exists() and self.config_path.exists():
            logger.info("Voix déjà téléchargée")
            return

        logger.info(f"Téléchargement de la voix {self.voice_info['name']}...")

        try:
            # Télécharger le modèle
            if not self.model_path.exists():
                import urllib.request
                urllib.request.urlretrieve(
                    self.voice_info['url'],
                    self.model_path
                )
                logger.info("Modèle téléchargé")

            # Télécharger la config
            if not self.config_path.exists():
                import urllib.request
                urllib.request.urlretrieve(
                    self.voice_info['config_url'],
                    self.config_path
                )
                logger.info("Configuration téléchargée")

            logger.info("Voix téléchargée avec succès")

        except Exception as e:
            logger.error(f"Erreur lors du téléchargement de la voix: {e}")
            raise

    def synthesize(self, text: str, output_file: Optional[str] = None) -> Optional[np.ndarray]:
        """
        Synthétise du texte en audio

        Args:
            text: Texte à synthétiser
            output_file: Chemin du fichier de sortie (optionnel, si None retourne l'audio)

        Returns:
            Array numpy avec l'audio si output_file est None, sinon None
        """
        if not text.strip():
            return None

        self.download_voice_if_needed()

        try:
            # Utiliser piper via subprocess
            # Note: piper-tts doit être installé et accessible dans le PATH
            # Alternative: utiliser la bibliothèque Python directement

            if output_file:
                # Écrire dans un fichier
                cmd = [
                    "piper",
                    "--model", str(self.model_path),
                    "--config", str(self.config_path),
                    "--output_file", output_file
                ]
                process = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                stdout, stderr = process.communicate(input=text.encode())

                if process.returncode != 0:
                    logger.error(f"Erreur Piper: {stderr.decode()}")
                    return None

                logger.debug(f"Audio synthétisé vers {output_file}")
                return None

            else:
                # Retourner l'audio brut
                cmd = [
                    "piper",
                    "--model", str(self.model_path),
                    "--config", str(self.config_path),
                    "--output-raw"
                ]
                process = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                stdout, stderr = process.communicate(input=text.encode())

                if process.returncode != 0:
                    logger.error(f"Erreur Piper: {stderr.decode()}")
                    return None

                # Convertir les bytes en array numpy (16-bit PCM)
                audio = np.frombuffer(stdout, dtype=np.int16)
                # Normaliser en float32 pour sounddevice
                audio = audio.astype(np.float32) / 32768.0

                logger.debug(f"Audio synthétisé: {len(audio)} samples")
                return audio

        except FileNotFoundError:
            logger.error("Piper non trouvé. Installez piper-tts: pip install piper-tts")
            return None
        except Exception as e:
            logger.error(f"Erreur lors de la synthèse: {e}")
            return None

    def speak(self, text: str, sample_rate: int = 22050):
        """
        Synthétise et joue le texte immédiatement

        Args:
            text: Texte à prononcer
            sample_rate: Fréquence d'échantillonnage (22050 par défaut pour Piper)
        """
        audio = self.synthesize(text)
        if audio is not None and len(audio) > 0:
            try:
                sd.play(audio, sample_rate)
                sd.wait()  # Attendre la fin de la lecture
            except Exception as e:
                logger.error(f"Erreur lors de la lecture audio: {e}")

    def get_sample_rate(self) -> int:
        """
        Retourne la fréquence d'échantillonnage de la voix

        Returns:
            Fréquence d'échantillonnage (généralement 22050 Hz pour Piper)
        """
        try:
            if self.config_path.exists():
                with open(self.config_path, 'r') as f:
                    config = json.load(f)
                    return config.get('audio', {}).get('sample_rate', 22050)
        except Exception:
            pass
        return 22050


def test_tts():
    """Test simple du moteur TTS"""
    print("Test du moteur TTS")

    tts = TTSEngine(language="fr")

    text = "Bonjour ! Je suis votre assistant vocal. Comment puis-je vous aider aujourd'hui ?"
    print(f"\nSynthèse et lecture: {text}")

    tts.speak(text)

    print("\nTest terminé")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_tts()
