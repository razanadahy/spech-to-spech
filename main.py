"""
Coach Vocal Local - Application principale
Orchestration de la boucle de conversation avec STT, LLM et TTS
"""

import sys
import yaml
import logging
import signal
from pathlib import Path
import re

from stt import STTEngine
from llm import LLMClient
from tts import TTSEngine
from audio_io import AudioCapture, AudioPlayer
from correction import CorrectionEngine
from vocab_tracker import VocabTracker

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class VoiceCoach:
    """Application principale du coach vocal"""

    def __init__(self, config_path: str = "config.yaml"):
        """
        Initialise l'application

        Args:
            config_path: Chemin du fichier de configuration
        """
        logger.info("Initialisation du Coach Vocal...")

        # Charger la configuration
        self.config = self._load_config(config_path)

        # Initialiser les composants
        self.stt = None
        self.llm = None
        self.tts = None
        self.audio_capture = None
        self.audio_player = None
        self.correction_engine = None
        self.vocab_tracker = None

        # État de l'application
        self.running = False
        self.turn_count = 0

        # Gérer Ctrl+C proprement
        signal.signal(signal.SIGINT, self._signal_handler)

    def _load_config(self, config_path: str) -> dict:
        """Charge la configuration depuis le fichier YAML"""
        config_file = Path(config_path)

        if not config_file.exists():
            logger.error(f"Fichier de configuration introuvable: {config_path}")
            sys.exit(1)

        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            logger.info("Configuration chargée")
            return config
        except Exception as e:
            logger.error(f"Erreur lors du chargement de la configuration: {e}")
            sys.exit(1)

    def initialize(self):
        """Initialise tous les composants"""
        print("\n🎙️ Coach Vocal Local - Initialisation")
        print("=" * 60)

        # STT
        print("📝 Chargement du moteur de reconnaissance vocale...")
        self.stt = STTEngine(
            model_size=self.config['stt_model'],
            language=self.config['target_language']
        )
        self.stt.load_model()

        # LLM
        print("🤖 Connexion au modèle de langage...")
        self.llm = LLMClient(
            model_name=self.config['llm_model'],
            persona=self.config['persona'],
            scenario=self.config['scenario'],
            target_language=self.config['target_language'],
            max_sentences=self.config['max_reply_sentences'],
            ollama_url=self.config.get('ollama_url', 'http://localhost:11434')
        )

        # TTS
        print("🔊 Chargement de la synthèse vocale...")
        self.tts = TTSEngine(language=self.config['target_language'])
        self.tts.download_voice_if_needed()

        # Audio I/O
        self.audio_capture = AudioCapture(
            sample_rate=16000,
            silence_threshold=self.config.get('silence_threshold', 500),
            silence_duration=self.config.get('silence_duration_s', 1.5),
            device=self.config.get('audio_input_device')
        )
        self.audio_player = AudioPlayer(sample_rate=self.tts.get_sample_rate())

        # Correction et vocabulaire
        self.correction_engine = CorrectionEngine(
            llm_client=self.llm,
            explanation_language=self.config['explanation_language']
        )
        self.vocab_tracker = VocabTracker()

        print("\n✅ Initialisation terminée!")
        print("=" * 60)

    def _signal_handler(self, sig, frame):
        """Gère l'interruption Ctrl+C"""
        print("\n\n⏸️  Interruption détectée...")
        self.running = False

    def _split_into_sentences(self, text: str) -> list:
        """
        Découpe le texte en phrases

        Args:
            text: Texte à découper

        Returns:
            Liste de phrases
        """
        # Simple découpage sur . ! ?
        sentences = re.split(r'([.!?]+)', text)

        # Recombiner les phrases avec leur ponctuation
        result = []
        for i in range(0, len(sentences) - 1, 2):
            sentence = (sentences[i] + sentences[i + 1]).strip()
            if sentence:
                result.append(sentence)

        # Ajouter la dernière phrase si pas de ponctuation finale
        if len(sentences) % 2 == 1 and sentences[-1].strip():
            result.append(sentences[-1].strip())

        return result if result else [text]

    def conversation_turn(self):
        """Exécute un tour de conversation"""
        self.turn_count += 1

        # 1. Écouter l'utilisateur
        print(f"\n🎤 Tour {self.turn_count} - À vous de parler...")
        user_audio = self.audio_capture.record_until_silence()

        if len(user_audio) < 1000:  # Trop court, probablement du silence
            print("⚠️  Aucune parole détectée, réessayez...")
            return

        # 2. Transcrire
        print("📝 Transcription...")
        user_text = self.stt.transcribe_audio(user_audio)

        if not user_text:
            print("⚠️  Impossible de transcrire, réessayez...")
            return

        print(f"💬 Vous: {user_text}")

        # 3. Correction si mode "each"
        if self.config['correction_mode'] == 'each':
            correction = self.correction_engine.analyze_turn(user_text)
            self.vocab_tracker.add_words_from_correction(correction, user_text)

            if correction.get('erreurs'):
                print(f"   💡 {len(correction['erreurs'])} erreur(s) détectée(s)")

        # 4. Générer la réponse du LLM
        print("🤖 Assistant: ", end="", flush=True)

        response_text = ""
        current_sentence = ""

        # Streaming avec synthèse par phrase
        for chunk in self.llm.generate_response(user_text):
            print(chunk, end="", flush=True)
            response_text += chunk
            current_sentence += chunk

            # Détecter la fin d'une phrase
            if any(punct in chunk for punct in ['.', '!', '?']):
                # Synthétiser et jouer cette phrase
                sentence = current_sentence.strip()
                if sentence:
                    audio = self.tts.synthesize(sentence)

                    if audio is not None and self.config.get('barge_in', True):
                        # Jouer avec possibilité d'interruption
                        self.audio_player.play(
                            audio,
                            interrupt_callback=lambda: self.audio_capture.is_speaking()
                        )
                    elif audio is not None:
                        # Jouer sans interruption
                        self.audio_player.play(audio)

                current_sentence = ""

        # Jouer la dernière phrase si elle n'a pas été jouée
        if current_sentence.strip():
            audio = self.tts.synthesize(current_sentence.strip())
            if audio is not None:
                self.audio_player.play(audio)

        print()  # Nouvelle ligne après la réponse

    def run(self):
        """Lance la boucle de conversation"""
        self.running = True

        # Message de bienvenue
        print("\n" + "=" * 60)
        print(f"👤 Persona: {self.config['persona']}")
        print(f"🎬 Scénario: {self.config['scenario']}")
        print(f"🌍 Langue: {self.config['target_language']}")
        print("=" * 60)
        print("\n💡 Parlez dans votre micro pour commencer")
        print("💡 Appuyez sur Ctrl+C pour terminer et obtenir le bilan\n")

        # Boucle principale
        try:
            while self.running:
                self.conversation_turn()

        except KeyboardInterrupt:
            print("\n\n⏸️  Session terminée")

        finally:
            self.finalize()

    def finalize(self):
        """Finalise la session et génère le bilan"""
        print("\n📊 Génération du bilan de session...")

        # Arrêter la capture audio
        if self.audio_capture:
            self.audio_capture.stop_recording()

        # Générer le bilan de correction
        conversation_history = self.llm.get_conversation_history()

        if conversation_history:
            report = self.correction_engine.generate_session_report(conversation_history)

            # Afficher le bilan
            self.correction_engine.print_report(report)

            # Sauvegarder la session
            self.correction_engine.save_session(report, conversation_history)

        # Afficher les mots difficiles
        if self.vocab_tracker:
            self.vocab_tracker.print_difficult_words(limit=5)

        print("\n👋 À bientôt pour une nouvelle session !\n")


def main():
    """Point d'entrée de l'application"""
    try:
        coach = VoiceCoach()
        coach.initialize()
        coach.run()

    except Exception as e:
        logger.error(f"Erreur fatale: {e}", exc_info=True)
        print(f"\n❌ Erreur: {e}")
        print("\n💡 Vérifiez que:")
        print("  1. Ollama est lancé (ollama serve)")
        print("  2. Le modèle est téléchargé (ollama pull qwen2.5:3b)")
        print("  3. Votre micro est branché et configuré")
        sys.exit(1)


if __name__ == "__main__":
    main()
