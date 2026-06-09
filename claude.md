# Documentation du projet - Coach Vocal Local

## Vue d'ensemble

Application 100% locale pour s'entraîner à parler une langue à l'oral avec un assistant IA qui joue un rôle et corrige les erreurs.

Date de création: 2026-06-08

## Architecture

### Stack technique
- **STT**: faster-whisper (modèles quantifiés int8)
- **LLM**: Ollama (API locale OpenAI-compatible)
- **TTS**: Piper (synthèse vocale CPU)
- **Audio**: sounddevice + numpy

### Flux de données
```
Micro → STT (faster-whisper) → LLM (Ollama) → TTS (Piper) → Haut-parleur
  ↑                                                              |
  └──────────────── Barge-in (interruption) ───────────────────┘
```

## Structure du projet

```
coach-vocal/
├── config.yaml              # Configuration principale
├── requirements.txt         # Dépendances Python
├── README.md               # Documentation utilisateur
├── brief-claude-code-coach-vocal.md  # Brief original
├── claude.md               # Ce fichier - documentation technique
├── main.py                 # Point d'entrée et orchestrateur
├── stt.py                  # Speech-to-Text (faster-whisper)
├── llm.py                  # Client Ollama avec streaming
├── tts.py                  # Text-to-Speech (Piper)
├── audio_io.py             # Capture micro, VAD, lecture, barge-in
├── correction.py           # Analyse des erreurs
├── vocab_tracker.py        # Suivi du vocabulaire
└── data/
    ├── voices/             # Voix Piper téléchargées
    ├── sessions/           # Historique des sessions (JSON)
    └── vocab_tracker.json  # Base de données de vocabulaire
```

## Modules implémentés

### 1. stt.py - Speech-to-Text
**Responsabilités:**
- Transcription audio → texte avec faster-whisper
- Support des modèles tiny, base, small
- Optimisé CPU avec quantification int8
- VAD intégré pour filtrer les segments sans parole

**Classes:**
- `STTEngine`: Moteur principal de transcription
  - `load_model()`: Charge le modèle en mémoire
  - `transcribe_audio(audio_data, sample_rate)`: Transcrit un buffer audio
  - `transcribe_file(audio_path)`: Transcrit un fichier audio

**Configuration:**
- `stt_model` dans config.yaml (tiny, base, small)
- Fonctionne à 16kHz (standard Whisper)

### 2. llm.py - Client LLM
**Responsabilités:**
- Communication avec Ollama en streaming
- Gestion du persona et du scénario
- Construction du prompt système pour brider les réponses
- Génération de corrections linguistiques

**Classes:**
- `LLMClient`: Client pour Ollama
  - `generate_response(user_message)`: Génère une réponse en streaming (yield)
  - `generate_correction(user_text, explanation_language)`: Analyse les erreurs
  - `get_conversation_history()`: Retourne l'historique
  - `clear_history()`: Efface l'historique

**Prompt système:**
- Injecte le persona et le scénario
- Force la réponse dans la langue cible
- Limite à `max_reply_sentences` phrases
- Ton naturel et conversationnel

**API Ollama:**
- Endpoint: `http://localhost:11434/api/chat`
- Streaming activé
- Options: `num_predict: 100`, `temperature: 0.7`

### 3. tts.py - Text-to-Speech
**Responsabilités:**
- Synthèse vocale avec Piper
- Téléchargement automatique des voix
- Support multi-langues (fr, en, es)

**Classes:**
- `TTSEngine`: Moteur de synthèse
  - `download_voice_if_needed()`: Télécharge la voix si absente
  - `synthesize(text, output_file)`: Synthétise du texte
  - `speak(text, sample_rate)`: Synthétise et joue immédiatement
  - `get_sample_rate()`: Retourne le sample rate de la voix

**Voix par défaut:**
- Français: `fr_FR-siwis-medium`
- Anglais: `en_US-lessac-medium`
- Espagnol: `es_ES-sharvard-medium`

**Format audio:**
- Sample rate: 22050 Hz
- Format: PCM 16-bit → float32 normalisé

### 4. audio_io.py - Audio Input/Output
**Responsabilités:**
- Capture microphone avec détection de silence (VAD)
- Lecture audio avec support du barge-in
- Détection de fin de parole

**Classes:**
- `AudioCapture`: Capture avec VAD
  - `start_recording()`: Démarre la capture
  - `stop_recording()`: Arrête la capture
  - `record_until_silence()`: Enregistre jusqu'au silence
  - `is_speaking()`: Détecte si quelqu'un parle (pour barge-in)

- `AudioPlayer`: Lecteur avec interruption
  - `play(audio, interrupt_callback)`: Joue avec possibilité d'interruption
  - `stop()`: Arrête la lecture immédiatement

**VAD simple:**
- Calcul RMS pour détecter le volume
- Seuil configurable (`silence_threshold`)
- Durée de silence configurable (`silence_duration_s`)

### 5. correction.py - Correction linguistique
**Responsabilités:**
- Analyse des erreurs de langue
- Génération de bilans de session
- Sauvegarde des sessions

**Classes:**
- `CorrectionEngine`: Moteur de correction
  - `analyze_turn(user_text)`: Analyse un tour de parole
  - `generate_session_report(conversation_history)`: Génère le bilan complet
  - `save_session(report, conversation_history)`: Sauvegarde en JSON
  - `print_report(report)`: Affiche le bilan formaté

**Modes de correction:**
- `end`: Bilan uniquement à la fin de la session
- `each`: Analyse après chaque tour utilisateur

**Format du bilan:**
```json
{
  "erreurs_recurrentes": [
    {"erreur": "...", "frequence": "souvent", "exemple": "..."}
  ],
  "expressions_ameliorees": [
    {"original": "...", "ameliore": "...", "explication": "..."}
  ],
  "points_forts": ["..."],
  "recommandations": ["..."],
  "statistiques": {
    "nombre_tours": 10,
    "nombre_erreurs": 5,
    "date": "..."
  }
}
```

### 6. vocab_tracker.py - Suivi du vocabulaire
**Responsabilités:**
- Enregistrement des mots/expressions difficiles
- Suivi des occurrences et contextes
- Statistiques et révision

**Classes:**
- `VocabTracker`: Tracker de vocabulaire
  - `add_word(word, context, difficulty_reason)`: Ajoute un mot
  - `add_words_from_correction(correction, user_text)`: Extrait des mots depuis une correction
  - `get_most_difficult_words(limit)`: Retourne les mots les plus fréquents
  - `get_recent_words(days)`: Retourne les mots récents
  - `print_difficult_words(limit)`: Affiche les mots difficiles

**Stockage:**
- Fichier JSON: `data/vocab_tracker.json`
- Structure par mot avec occurrences, contextes, raisons

### 7. main.py - Orchestrateur
**Responsabilités:**
- Initialisation de tous les composants
- Boucle de conversation principale
- Gestion des signaux (Ctrl+C)
- Finalisation et génération du bilan

**Classes:**
- `VoiceCoach`: Application principale
  - `initialize()`: Initialise tous les composants
  - `conversation_turn()`: Exécute un tour de conversation
  - `run()`: Lance la boucle principale
  - `finalize()`: Génère le bilan et sauvegarde

**Flux d'un tour de conversation:**
1. Écouter l'utilisateur (capture audio)
2. Transcrire avec STT
3. Optionnel: analyser les erreurs (mode "each")
4. Générer la réponse LLM en streaming
5. Synthétiser et jouer phrase par phrase
6. Détecter barge-in et interrompre si nécessaire

## Configuration (config.yaml)

```yaml
target_language: "fr"        # Langue à pratiquer
explanation_language: "fr"   # Langue des corrections
persona: "..."              # Description du personnage
scenario: "..."             # Description du scénario
llm_model: "qwen2.5:3b"     # Modèle Ollama
stt_model: "base"           # Modèle Whisper (tiny/base/small)
max_reply_sentences: 2      # Limite de phrases par réponse
correction_mode: "end"      # "end" ou "each"
barge_in: true              # Permettre l'interruption
silence_threshold: 500      # Seuil RMS pour silence
silence_duration_s: 1.5     # Durée de silence (secondes)
ollama_url: "http://localhost:11434"
```

## Installation

### Prérequis système
1. **Ollama**: `ollama pull qwen2.5:3b`
2. **Python 3.8+**
3. **PortAudio** (Linux: `apt-get install portaudio19-dev`)

### Dépendances Python
```bash
pip install -r requirements.txt
```

Contenu de requirements.txt:
- faster-whisper==1.0.3
- requests>=2.31.0
- piper-tts>=1.2.0
- sounddevice>=0.4.6
- numpy>=1.24.0
- pyyaml>=6.0
- python-dotenv>=1.0.0

## Utilisation

### Lancer l'application
```bash
python main.py
```

### Workflow utilisateur
1. Parler dans le micro
2. Attendre la transcription
3. Écouter la réponse de l'assistant
4. Optionnel: interrompre en parlant (barge-in)
5. Répéter
6. Ctrl+C pour terminer et voir le bilan

## Contraintes matérielles

### Configuration cible
- CPU: Intel Core i5 (pas de GPU)
- RAM: 12 Go total
- Latence visée: 2-5 secondes par tour

### Budget RAM estimé
- OS: ~3 Go
- STT (base int8): ~1 Go
- LLM (3B Q4): ~3 Go
- TTS: ~0.5 Go
- **Total: ~7-8 Go**

### Optimisations appliquées
1. Modèles quantifiés (int8 pour STT, Q4 pour LLM)
2. Streaming LLM + TTS par phrase (réduit latence perçue)
3. Réponses bridées à 2 phrases (`num_predict: 100`)
4. VAD simple sans modèle lourd
5. Pas de cache audio, traitement au fil de l'eau

### Fallback si trop lent
- LLM: `llama3.2:1b` au lieu de 3B
- STT: `tiny` au lieu de `base`

## Tests

### Tester chaque module
```bash
# STT
python stt.py

# LLM
python llm.py

# TTS
python tts.py

# Audio I/O
python audio_io.py

# Vocabulaire
python vocab_tracker.py
```

### Test complet
```bash
python main.py
```

## Données générées

### data/sessions/
Fichiers JSON avec:
- Historique de conversation
- Bilan de correction
- Détail des erreurs
- Timestamp

Format: `session_YYYYMMDD_HHMMSS.json`

### data/vocab_tracker.json
Base de données de vocabulaire avec:
- Mots/expressions
- Occurrences
- Contextes d'utilisation
- Raisons de difficulté

### data/voices/
Modèles Piper téléchargés:
- Fichier .onnx (modèle)
- Fichier .onnx.json (configuration)

## Améliorations possibles

### Court terme
1. Améliorer la détection de fin de phrase pour le streaming TTS
2. Ajouter des commandes vocales ("stop", "répète", etc.)
3. Support de plus de langues
4. Interface web simple

### Moyen terme
1. VAD avec modèle Silero (plus précis)
2. Correction en temps réel (overlays visuels)
3. Historique de progression sur le temps
4. Exercices ciblés sur les erreurs récurrentes

### Long terme
1. Mode multi-utilisateur
2. Scénarios interactifs avec branches
3. Évaluation CEFR automatique
4. Synchronisation cloud optionnelle

## Dépannage

### "Connection refused" Ollama
```bash
ollama serve
```

### "No default input device"
Vérifier la configuration du micro dans les paramètres système.

### Latence trop élevée
1. Réduire `max_reply_sentences` à 1
2. Changer `llm_model` pour `llama3.2:1b`
3. Changer `stt_model` pour `tiny`

### Erreur Piper
```bash
pip install --upgrade piper-tts
```

### Audio haché ou coupé
Augmenter le buffer size de sounddevice (modifier audio_io.py).

## Notes pour futures sessions

### Modification de la configuration
Éditer `config.yaml` pour changer:
- Persona et scénario
- Langue cible
- Sensibilité du VAD
- Mode de correction

### Ajout de nouvelles voix
Modifier `VOICE_MODELS` dans `tts.py` en suivant le même format.

### Changement de modèle LLM
1. Télécharger: `ollama pull <model>`
2. Modifier `llm_model` dans `config.yaml`
3. Ajuster `num_predict` si nécessaire

### Extension du vocabulaire tracker
Modifier `vocab_tracker.py` pour ajouter:
- Export Anki
- Flashcards intégrées
- Statistiques avancées

## Références

- Ollama: https://ollama.com
- faster-whisper: https://github.com/SYSTRAN/faster-whisper
- Piper: https://github.com/rhasspy/piper
- Voix Piper: https://huggingface.co/rhasspy/piper-voices

---

**Projet créé le**: 2026-06-08
**Dernière mise à jour**: 2026-06-08
**Statut**: Implémentation complète, tests requis
