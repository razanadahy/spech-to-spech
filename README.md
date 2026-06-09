# Coach Vocal Local

Application 100% locale pour s'entraîner à parler une langue à l'oral avec un assistant IA qui joue un rôle et corrige vos erreurs.

## Prérequis

### 1. Ollama
Installer Ollama depuis [ollama.com](https://ollama.com)

Télécharger le modèle :
```bash
ollama pull qwen2.5:3b
```

### 2. Python
Python 3.8+ requis.

### 3. Dépendances système

**Windows :**
Aucune dépendance système supplémentaire normalement requise.

**Linux :**
```bash
sudo apt-get install portaudio19-dev python3-pyaudio
```

**macOS :**
```bash
brew install portaudio
```

## Installation

1. Créer un environnement virtuel :
```bash
python -m venv .venv
```

2. Activer l'environnement :
- Windows : `.venv\Scripts\activate`
- Linux/macOS : `source .venv/bin/activate`

3. Installer les dépendances :
```bash
pip install -r requirements.txt
```

## Configuration

Modifier `config.yaml` pour ajuster :
- La langue cible (`target_language`)
- Le persona et le scénario
- Le modèle LLM
- Les paramètres de détection de silence

## Utilisation

1. Vérifier qu'Ollama est lancé :
```bash
ollama serve
```

2. Lancer le coach vocal :
```bash
python main.py
```

3. Parler dans votre microphone. L'assistant répond à voix haute.

4. Interrompre l'assistant en parlant (barge-in).

5. Terminer avec Ctrl+C pour obtenir le bilan de correction.

## Structure du projet

```
coach-vocal/
├── config.yaml           # Configuration principale
├── requirements.txt      # Dépendances Python
├── README.md            # Ce fichier
├── main.py              # Point d'entrée
├── audio_io.py          # Capture micro, VAD, lecture, barge-in
├── stt.py               # Speech-to-Text (faster-whisper)
├── llm.py               # Client Ollama avec streaming
├── tts.py               # Text-to-Speech (Piper)
├── correction.py        # Analyse des erreurs
├── vocab_tracker.py     # Suivi du vocabulaire
└── data/
    ├── voices/          # Voix Piper téléchargées
    └── sessions/        # Historique des sessions
```

## Contraintes matérielles

Conçu pour fonctionner sur :
- CPU : Intel Core i5 (pas de GPU requis)
- RAM : 12 Go
- Latence attendue : 2-5 secondes par tour

## Dépannage

**Problème : "Ollama connection refused"**
- Vérifier qu'Ollama est lancé : `ollama serve`

**Problème : "No default input device"**
- Vérifier que votre micro est branché et configuré comme périphérique par défaut

**Problème : Latence trop élevée**
- Essayer un modèle plus petit : `llama3.2:1b` dans `config.yaml`
- Réduire `stt_model` à `tiny`

## Licence

Projet personnel - usage libre
