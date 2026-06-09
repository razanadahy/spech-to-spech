"""
Module Audio I/O - Gestion du microphone, VAD et barge-in
Capture audio avec détection de silence et interruption de la lecture
"""

import sounddevice as sd
import numpy as np
import queue
import threading
import logging
from typing import Optional, Callable

logger = logging.getLogger(__name__)


def get_default_input_device() -> Optional[int]:
    """
    Détecte automatiquement le premier périphérique d'entrée audio disponible

    Returns:
        L'index du device d'entrée, ou None si aucun n'est trouvé
    """
    try:
        devices = sd.query_devices()

        # Chercher le premier device avec au moins 1 canal d'entrée
        for i, device in enumerate(devices):
            if isinstance(device, dict):
                max_input_channels = device.get('max_input_channels', 0)
            else:
                max_input_channels = device.get('max_input_channels', 0) if hasattr(device, 'get') else 0

            if max_input_channels > 0:
                logger.info(f"Device d'entrée auto-détecté: {i} - {device.get('name', 'Unknown')}")
                return i

        logger.warning("Aucun périphérique d'entrée audio détecté")
        return None

    except Exception as e:
        logger.error(f"Erreur lors de la détection du device: {e}")
        return None


class AudioCapture:
    """Capture audio avec détection de fin de parole (VAD simple)"""

    def __init__(
        self,
        sample_rate: int = 16000,
        silence_threshold: float = 500,
        silence_duration: float = 1.5,
        device: Optional[int] = None
    ):
        """
        Initialise le système de capture audio

        Args:
            sample_rate: Fréquence d'échantillonnage (16000 Hz pour Whisper)
            silence_threshold: Seuil RMS pour détecter le silence
            silence_duration: Durée de silence pour considérer la fin du tour (secondes)
            device: Index du périphérique audio (None = auto-détection)
        """
        self.sample_rate = sample_rate
        self.silence_threshold = silence_threshold
        self.silence_duration = silence_duration

        # Auto-détecter le device si non spécifié
        if device is None:
            device = get_default_input_device()
            if device is None:
                raise RuntimeError("Aucun périphérique d'entrée audio trouvé. Vérifiez votre microphone.")

        self.device = device

        self.audio_queue = queue.Queue()
        self.is_recording = False
        self.stream = None

        logger.info(f"AudioCapture initialisé - device: {device}, seuil: {silence_threshold}, durée silence: {silence_duration}s")

    def _audio_callback(self, indata, frames, time_info, status):
        """Callback appelé pour chaque bloc audio capturé"""
        if status:
            logger.warning(f"Status audio: {status}")

        # Ajouter l'audio à la queue
        self.audio_queue.put(indata.copy())

    def start_recording(self):
        """Démarre la capture audio"""
        if self.is_recording:
            return

        self.is_recording = True
        self.audio_queue = queue.Queue()

        try:
            self.stream = sd.InputStream(
                device=self.device,
                samplerate=self.sample_rate,
                channels=1,
                dtype=np.float32,
                callback=self._audio_callback
            )
            self.stream.start()
            logger.debug("Enregistrement démarré")

        except Exception as e:
            logger.error(f"Erreur lors du démarrage de l'enregistrement: {e}")
            self.is_recording = False
            raise

    def stop_recording(self):
        """Arrête la capture audio"""
        if not self.is_recording:
            return

        self.is_recording = False

        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None

        logger.debug("Enregistrement arrêté")

    def record_until_silence(self) -> np.ndarray:
        """
        Enregistre jusqu'à détecter un silence prolongé

        Returns:
            Array numpy contenant l'audio enregistré
        """
        if not self.is_recording:
            self.start_recording()

        audio_chunks = []
        silence_chunks = 0
        max_silence_chunks = int(self.silence_duration * self.sample_rate / 512)  # 512 = taille typique des blocs

        logger.debug("En attente de parole...")

        try:
            while True:
                # Récupérer l'audio de la queue
                chunk = self.audio_queue.get(timeout=0.1)
                audio_chunks.append(chunk)

                # Calculer le RMS (Root Mean Square) pour détecter le volume
                rms = np.sqrt(np.mean(chunk ** 2)) * 32768  # Convertir en échelle int16

                if rms < self.silence_threshold:
                    silence_chunks += 1
                else:
                    silence_chunks = 0  # Réinitialiser si on détecte de la parole

                # Si on a détecté suffisamment de silence
                if silence_chunks > max_silence_chunks and len(audio_chunks) > 10:
                    logger.debug(f"Silence détecté après {len(audio_chunks)} chunks")
                    break

        except queue.Empty:
            pass
        except KeyboardInterrupt:
            logger.info("Enregistrement interrompu")

        # Concaténer tous les chunks
        if audio_chunks:
            audio = np.concatenate(audio_chunks, axis=0).flatten()
            logger.debug(f"Audio capturé: {len(audio)} samples, {len(audio) / self.sample_rate:.2f}s")
            return audio
        else:
            return np.array([], dtype=np.float32)

    def is_speaking(self) -> bool:
        """
        Détecte si quelqu'un parle actuellement (pour le barge-in)

        Returns:
            True si de la parole est détectée
        """
        if not self.is_recording:
            return False

        try:
            # Vérifier les derniers chunks dans la queue sans les retirer
            temp_chunks = []
            speaking = False

            # Récupérer jusqu'à 5 chunks pour analyser
            for _ in range(5):
                try:
                    chunk = self.audio_queue.get_nowait()
                    temp_chunks.append(chunk)

                    rms = np.sqrt(np.mean(chunk ** 2)) * 32768
                    if rms >= self.silence_threshold:
                        speaking = True

                except queue.Empty:
                    break

            # Remettre les chunks dans la queue
            for chunk in temp_chunks:
                self.audio_queue.put(chunk)

            return speaking

        except Exception as e:
            logger.error(f"Erreur lors de la détection de parole: {e}")
            return False


class AudioPlayer:
    """Lecteur audio avec support du barge-in"""

    def __init__(self, sample_rate: int = 22050):
        """
        Initialise le lecteur audio

        Args:
            sample_rate: Fréquence d'échantillonnage
        """
        self.sample_rate = sample_rate
        self.is_playing = False
        self.should_stop = False
        self._play_thread = None

        logger.info(f"AudioPlayer initialisé - {sample_rate} Hz")

    def play(
        self,
        audio: np.ndarray,
        interrupt_callback: Optional[Callable[[], bool]] = None
    ):
        """
        Joue l'audio avec possibilité d'interruption

        Args:
            audio: Array numpy contenant l'audio
            interrupt_callback: Fonction qui retourne True si on doit interrompre
        """
        if audio is None or len(audio) == 0:
            return

        self.is_playing = True
        self.should_stop = False

        try:
            # Si un callback d'interruption est fourni, jouer en thread
            if interrupt_callback:
                self._play_with_interrupt(audio, interrupt_callback)
            else:
                # Jouer directement
                sd.play(audio, self.sample_rate)
                sd.wait()

        except Exception as e:
            logger.error(f"Erreur lors de la lecture audio: {e}")
        finally:
            self.is_playing = False

    def _play_with_interrupt(self, audio: np.ndarray, interrupt_callback: Callable[[], bool]):
        """Joue l'audio avec vérification périodique d'interruption"""

        # Démarrer la lecture
        sd.play(audio, self.sample_rate)

        # Vérifier périodiquement si on doit interrompre
        while sd.get_stream().active:
            if interrupt_callback():
                logger.debug("Interruption détectée - arrêt de la lecture")
                sd.stop()
                self.should_stop = True
                break

            # Attendre un peu avant de revérifier
            sd.sleep(100)  # 100ms

        if not self.should_stop:
            sd.wait()

    def stop(self):
        """Arrête la lecture audio immédiatement"""
        if self.is_playing:
            sd.stop()
            self.should_stop = True
            self.is_playing = False
            logger.debug("Lecture arrêtée")


def test_audio_io():
    """Test simple de capture et lecture audio"""
    print("Test du système audio")
    print("=" * 50)

    # Test de capture
    print("\nTest de capture audio")
    print("Parlez pendant quelques secondes, puis restez silencieux...")

    capture = AudioCapture(
        sample_rate=16000,
        silence_threshold=500,
        silence_duration=1.5
    )

    audio = capture.record_until_silence()
    capture.stop_recording()

    print(f"Audio capturé: {len(audio)} samples ({len(audio) / 16000:.2f}s)")

    # Test de lecture
    print("\nTest de lecture audio")
    print("Lecture de l'audio capturé...")

    player = AudioPlayer(sample_rate=16000)
    player.play(audio)

    print("\nTest terminé")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_audio_io()
