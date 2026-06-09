"""
Module STT (Speech-to-Text) avec support faster-whisper et openai-whisper
Optimisé pour CPU avec modèles quantifiés int8
"""

import numpy as np
from typing import Optional
import logging
import tempfile
import os

logger = logging.getLogger(__name__)

# Détection du backend disponible
USE_FASTER_WHISPER = False
try:
    from faster_whisper import WhisperModel
    USE_FASTER_WHISPER = True
    logger.info("Backend: faster-whisper (rapide, optimisé)")
except ImportError:
    try:
        import whisper
        logger.info("Backend: openai-whisper (plus lent, pas de compilation requise)")
    except ImportError:
        logger.error("Aucun backend Whisper trouvé. Installez faster-whisper ou openai-whisper")
        raise


class STTEngine:
    """Moteur de transcription vocale avec faster-whisper"""

    def __init__(self, model_size: str = "base", language: str = "fr"):
        """
        Initialise le moteur STT

        Args:
            model_size: Taille du modèle (tiny, base, small)
            language: Code langue (fr, en, es, etc.)
        """
        self.model_size = model_size
        self.language = language
        self.model = None

        logger.info(f"Initialisation STT - modèle: {model_size}, langue: {language}")

    def load_model(self):
        """Charge le modèle Whisper en mémoire"""
        if self.model is not None:
            return

        try:
            if USE_FASTER_WHISPER:
                # device="cpu" + compute_type="int8" pour optimisation CPU
                self.model = WhisperModel(
                    self.model_size,
                    device="cpu",
                    compute_type="int8"
                )
            else:
                # openai-whisper
                import whisper
                self.model = whisper.load_model(self.model_size)

            logger.info(f"Modèle {self.model_size} chargé avec succès")
        except Exception as e:
            logger.error(f"Erreur lors du chargement du modèle: {e}")
            raise

    def transcribe_audio(self, audio_data: np.ndarray, sample_rate: int = 16000) -> str:
        """
        Transcrit un buffer audio en texte

        Args:
            audio_data: Array numpy contenant l'audio (float32)
            sample_rate: Fréquence d'échantillonnage (16000 par défaut)

        Returns:
            Texte transcrit
        """
        if self.model is None:
            self.load_model()

        try:
            # Convertir en float32 si nécessaire
            if audio_data.dtype != np.float32:
                audio_data = audio_data.astype(np.float32)

            if USE_FASTER_WHISPER:
                # faster-whisper: peut transcrire directement depuis numpy
                segments, info = self.model.transcribe(
                    audio_data,
                    language=self.language,
                    beam_size=1,  # Plus rapide pour temps réel
                    vad_filter=True,  # Filtre les segments sans parole
                    vad_parameters=dict(
                        min_silence_duration_ms=500
                    )
                )
                # Assembler tous les segments
                text = " ".join([segment.text.strip() for segment in segments])
            else:
                # openai-whisper: transcrit directement depuis numpy
                result = self.model.transcribe(
                    audio_data,
                    language=self.language,
                    fp16=False  # CPU ne supporte pas fp16
                )
                text = result["text"].strip()

            logger.debug(f"Transcription: '{text}'")
            return text.strip()

        except Exception as e:
            logger.error(f"Erreur lors de la transcription: {e}")
            return ""

    def transcribe_file(self, audio_path: str) -> str:
        """
        Transcrit un fichier audio

        Args:
            audio_path: Chemin vers le fichier audio

        Returns:
            Texte transcrit
        """
        if self.model is None:
            self.load_model()

        try:
            if USE_FASTER_WHISPER:
                segments, info = self.model.transcribe(
                    audio_path,
                    language=self.language,
                    beam_size=1,
                    vad_filter=True
                )
                text = " ".join([segment.text.strip() for segment in segments])
            else:
                result = self.model.transcribe(
                    audio_path,
                    language=self.language,
                    fp16=False
                )
                text = result["text"].strip()

            logger.info(f"Fichier transcrit: {len(text)} caractères")
            return text.strip()

        except Exception as e:
            logger.error(f"Erreur lors de la transcription du fichier: {e}")
            return ""


def test_stt():
    """Test simple du moteur STT"""
    import sounddevice as sd

    print("Test du moteur STT")
    print("Parlez pendant 3 secondes...")

    # Enregistrer 3 secondes
    sample_rate = 16000
    duration = 3
    audio = sd.rec(
        int(duration * sample_rate),
        samplerate=sample_rate,
        channels=1,
        dtype=np.float32
    )
    sd.wait()

    # Transcrire
    stt = STTEngine(model_size="base", language="fr")
    text = stt.transcribe_audio(audio.flatten(), sample_rate)

    print(f"\nTranscription: {text}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_stt()
