# Installation sur Windows

## Problème de compilation sur Windows

Sur Windows, certains packages Python nécessitent une compilation (Visual C++). Ce guide propose des solutions.

## Solution 1 : Utiliser openai-whisper (RECOMMANDÉ pour démarrer rapidement)

Cette solution évite toute compilation.

### Étapes :

1. **Activer l'environnement virtuel** :
```powershell
.venv\Scripts\activate
```

2. **Installer les dépendances** :
```powershell
pip install -r requirements.txt
```

Le `requirements.txt` modifié utilise `openai-whisper` au lieu de `faster-whisper`.

**Note** : `openai-whisper` est plus lent (~2-3x) mais fonctionne sans compilation.

## Solution 2 : Installer Visual C++ Build Tools (pour faster-whisper)

Si vous voulez utiliser `faster-whisper` (plus rapide), installez les Build Tools :

### Étapes :

1. **Télécharger les Build Tools** :
   https://visualstudio.microsoft.com/visual-cpp-build-tools/

2. **Installer avec l'option** "Desktop development with C++"
   - Taille : ~5-7 Go
   - Durée : 15-30 minutes

3. **Redémarrer votre terminal**

4. **Modifier requirements.txt** :
```txt
# Décommenter faster-whisper
faster-whisper==1.0.3

# Commenter openai-whisper
# openai-whisper>=20231117
```

5. **Installer** :
```powershell
pip install -r requirements.txt
```

## Vérification de l'installation

### Test STT :
```powershell
python stt.py
```

### Test complet :
```powershell
# 1. Lancer Ollama
ollama serve

# 2. Dans un autre terminal
ollama pull qwen2.5:3b

# 3. Lancer l'application
python main.py
```

## Comparaison des backends

| Backend | Vitesse | Installation | Latence (base) |
|---------|---------|--------------|----------------|
| **faster-whisper** | ⚡⚡⚡ Rapide | ❌ Compilation requise | ~0.5-1s |
| **openai-whisper** | ⚡⚡ Moyen | ✅ Aucune compilation | ~1-2s |

Pour un usage régulier, `faster-whisper` est recommandé, mais `openai-whisper` fonctionne très bien pour débuter.

## Problème avec piper-tts

Si `piper-tts` pose aussi problème, vous pouvez :

1. **Utiliser pyttsx3** (TTS natif Windows) :
```powershell
pip install pyttsx3
```

2. **Modifier tts.py** pour utiliser pyttsx3 à la place de Piper

Mais essayez d'abord avec Piper, il devrait fonctionner avec la version wheels précompilée.

## Dépannage

### "error: Microsoft Visual C++ 14.0 or greater is required"
→ Utilisez openai-whisper (déjà configuré dans requirements.txt)

### "No module named 'whisper'"
→ Vérifiez que vous êtes dans le venv : `.venv\Scripts\activate`

### Ollama connection refused
→ Lancez `ollama serve` dans un terminal séparé

## Prochaines étapes

Une fois installé, consultez :
- `README.md` pour l'utilisation
- `claude.md` pour la documentation technique
