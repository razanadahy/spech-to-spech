# Brief de projet — Coach vocal local pour s'entraîner à parler

> **Comment utiliser ce fichier :** colle ce contenu dans Claude Code (ou place-le à la racine du dépôt sous le nom `BRIEF.md` et dis à Claude Code : « Lis BRIEF.md et construis le projet en suivant le plan d'implémentation »). Claude Code doit travailler par étapes, faire valider chaque étape, et tester au fur et à mesure.

---

## 1. Objectif

Construire une application **100 % locale** (aucune donnée ne sort de la machine) qui permet de **s'entraîner à parler une langue à l'oral**. L'utilisateur parle dans son micro, un LLM joue un **rôle / scénario** et répond à voix haute, puis fournit une **correction** des erreurs de langue. C'est une boucle d'apprentissage, pas un simple assistant vocal.

Fonctionnalités clés :
- Conversation vocale en temps quasi réel (parler → entendre une réponse).
- **Mode jeu de rôle** : un persona + un scénario configurables (serveur de café, recruteur, collègue, etc.).
- **Couche de correction** : à la fin de chaque session (et en option après chaque tour), le LLM liste les erreurs de grammaire/vocabulaire et propose des tournures plus naturelles.
- **Suivi du vocabulaire** : les mots/expressions sur lesquels l'utilisateur bute sont enregistrés pour révision.
- **Barge-in** : la voix de l'assistant s'arrête dès que l'utilisateur recommence à parler.

---

## 2. Contraintes matérielles (IMPORTANT — dimensionner pour ça)

- CPU : Intel Core i5, **pas de GPU dédié** → tout doit tourner sur CPU.
- RAM : **12 Go au total** (l'OS, le STT, le TTS et le LLM doivent tenir ensemble).
- Conséquences directes sur les choix :
  - LLM **3B quantifié Q4** maximum par défaut (un 8B sur CPU serait trop lent, ~10-25 s par réponse).
  - Réponses du LLM **bridées à 1-2 phrases** (`num_predict` bas) pour garder la latence basse.
  - STT en modèle **petit + quantifié int8**.
  - TTS **CPU temps réel** (Piper).
- Budget RAM cible : OS ~3 Go + STT ~1 Go + TTS ~0,5 Go + LLM 3B Q4 ~3 Go ≈ 7-8 Go. **Ne pas dépasser.**
- Latence attendue, réaliste, à viser : **2-5 secondes** par tour. Si c'est trop lent, basculer sur un LLM 1B (voir fallback).

---

## 3. Stack technique (choix adaptés au matériel)

| Composant | Outil | Modèle par défaut | Fallback (plus rapide) |
|---|---|---|---|
| **STT** (voix→texte) | `faster-whisper` | `base` int8 | `tiny` int8 |
| **LLM** (cerveau) | **Ollama** (API locale OpenAI-compatible) | `qwen2.5:3b` ou `llama3.2:3b` (Q4) | `llama3.2:1b` |
| **TTS** (texte→voix) | **Piper** | voix de la langue cible | — |
| **Audio I/O** | `sounddevice` + `numpy` | — | — |

Notes pour Claude Code :
- Le LLM est servi par Ollama sur `http://localhost:11434`. Utiliser le streaming pour commencer à parler dès la première phrase.
- Choisir le modèle LLM par défaut selon la qualité dans la langue cible : Qwen2.5 et Llama 3.2 gèrent correctement le français/anglais/espagnol ; Mistral 7B est bon en français mais plus lourd (ne l'activer que si l'utilisateur le demande).
- Piper a des packs de voix par langue : télécharger automatiquement la voix correspondant à `TARGET_LANGUAGE`.

---

## 4. Configuration (un seul fichier `config.py` ou `config.yaml`)

Tout ce qui suit doit être facilement modifiable en haut du projet :

```yaml
target_language: "fr"        # langue à pratiquer (par défaut : français)
explanation_language: "fr"   # langue des corrections/explications
persona: "Un serveur sympathique dans un café parisien"
scenario: "L'utilisateur entre et veut commander un café et discuter."
llm_model: "qwen2.5:3b"
stt_model: "base"            # tiny | base | small
max_reply_sentences: 2       # bride la longueur des réponses
correction_mode: "end"       # "end" (fin de session) ou "each" (chaque tour)
barge_in: true
```

> ⚠️ Si la langue cible n'est pas claire, **demander à l'utilisateur au démarrage** (CLI prompt) plutôt que de supposer. Par défaut : français.

---

## 5. Architecture / flux de données

```
┌──────────┐   audio    ┌─────────────┐  texte   ┌──────────┐  texte   ┌──────────┐  audio   ┌──────────┐
│  Micro   │──────────▶│ STT          │────────▶│ LLM       │────────▶│ TTS      │────────▶│ Haut-    │
│ (capture)│            │faster-whisper│         │ (Ollama,  │ streaming│ (Piper)  │          │ parleur  │
└──────────┘            └─────────────┘          │ persona)  │         └──────────┘          └──────────┘
     ▲                                            └──────────┘
     │  barge-in : si l'utilisateur parle pendant la lecture TTS → couper le TTS
     └───────────────────────────────────────────────────────────────────────────

Détection de fin de parole : VAD par seuil de silence (silence_threshold + durée de silence).
Historique de conversation conservé en mémoire et passé au LLM à chaque tour.
Les erreurs détectées sont accumulées pour la phase de correction.
```

---

## 6. Structure de fichiers suggérée

```
coach-vocal/
├── BRIEF.md
├── config.yaml
├── requirements.txt
├── README.md            # installation + lancement, par OS
├── main.py              # orchestrateur : boucle de conversation
├── audio_io.py          # capture micro, VAD/silence, lecture, barge-in
├── stt.py               # wrapper faster-whisper
├── llm.py               # client Ollama (streaming) + construction du prompt persona
├── tts.py               # wrapper Piper (téléchargement de voix inclus)
├── correction.py        # analyse des erreurs + génération du bilan
├── vocab_tracker.py     # enregistrement des mots difficiles (JSON local)
└── data/
    ├── voices/          # voix Piper téléchargées
    └── sessions/        # transcriptions + bilans de correction (JSON)
```

---

## 7. Détails d'implémentation à respecter

**Prompt système du LLM (rôle + concision) :**
- Injecter `persona` et `scenario`.
- Instruire explicitement : répondre **dans la langue cible**, rester dans le personnage, **maximum `max_reply_sentences` phrases**, pas de listes ni de markdown, ton naturel et oral. (Un modèle non bridé répond trop long et tue la latence.)

**Streaming + TTS par phrase :** dès qu'une phrase complète est reçue du LLM (détecter `.` `!` `?`), l'envoyer à Piper sans attendre la fin de la génération → réduit le temps avant la première parole.

**Barge-in :** pendant la lecture TTS, continuer à écouter le micro ; si la VAD détecte de la parole au-dessus du seuil, **stopper immédiatement la lecture** et repartir en capture.

**VAD simple :** détection de fin de tour par silence (paramètres `silence_threshold`, `silence_duration_s`), pas besoin de modèle VAD lourd.

**Couche de correction (`correction.py`) :**
- En mode `each` : après chaque tour utilisateur, un appel LLM séparé (silencieux, non lu à voix haute) qui renvoie un JSON `{erreurs: [...], suggestions: [...]}`.
- En mode `end` : à la fin (Ctrl+C ou commande « stop »), repasser toute la transcription utilisateur au LLM pour un bilan : erreurs récurrentes, corrections, 3-5 expressions plus naturelles à réutiliser.
- Sauvegarder le bilan dans `data/sessions/`.

**Robustesse :** chaque composant doit avoir un fallback (modèle plus petit, message d'erreur clair si Ollama n'est pas lancé, si le micro est absent, etc.). Forbidden : aucune commande vocale ne doit pouvoir exécuter de code système.

---

## 8. Plan d'implémentation (étapes pour Claude Code)

Travailler **étape par étape**, tester chaque brique isolément avant d'assembler :

1. **Setup** : créer la structure, `requirements.txt`, `config.yaml`, `README.md`. Vérifier qu'Ollama est installé et tirer le modèle (`ollama pull qwen2.5:3b`).
2. **STT** : `stt.py` — transcrire un fichier audio de test, puis le micro en direct. Mesurer la latence.
3. **LLM** : `llm.py` — connexion Ollama en streaming, prompt persona, vérifier que les réponses sont courtes et dans la bonne langue.
4. **TTS** : `tts.py` — télécharger la voix Piper de la langue, synthétiser une phrase, la jouer.
5. **Boucle simple** : `main.py` — enchaîner STT → LLM → TTS sans barge-in. Conversation basique qui marche.
6. **Audio I/O + VAD + barge-in** : `audio_io.py` — détection de silence pour la fin de tour, interruption de la lecture.
7. **Correction + vocabulaire** : `correction.py` et `vocab_tracker.py`.
8. **Polish** : gestion des erreurs, README clair (installation Windows/Linux), commande « stop » propre, mesure de latence affichée en debug.

À chaque étape : expliquer ce qui a été fait, comment le tester manuellement, et demander validation avant de continuer.

---

## 9. Installation / dépendances (à mettre dans le README)

- **Ollama** : installer depuis ollama.com, puis `ollama pull qwen2.5:3b`.
- **Python** : `faster-whisper`, `piper-tts`, `sounddevice`, `numpy`, `requests`, `pyyaml`.
- Détecter l'OS de l'utilisateur et adapter les instructions (Windows vs Linux : dépendances audio comme PortAudio peuvent différer). **Demander l'OS si ce n'est pas évident.**

---

## 10. Critères d'acceptation (« le projet est fini quand… »)

- Je lance `python main.py`, je parle au micro, j'entends une réponse vocale dans la langue cible en **moins de ~5 s**.
- L'assistant reste dans son personnage et répond en 1-2 phrases.
- Je peux l'interrompre en parlant (barge-in fonctionne).
- À la fin de la session, j'obtiens un bilan de mes erreurs et des suggestions, sauvegardé en local.
- Tout tourne sur CPU avec 12 Go de RAM sans saturer la mémoire.
- Aucune connexion réseau requise une fois les modèles téléchargés.
