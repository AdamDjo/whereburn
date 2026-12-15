# whereburn

**Où sont passés mes tokens ?** `whereburn` lit les journaux de session que Codex et
Claude Code gardent déjà sur ton ordinateur, et explique en mots simples pourquoi une
session a consommé autant de tokens, avec une correction concrète pour chaque cause.

[Read in English](README.md)

- Lit les journaux de Codex (`$CODEX_HOME/sessions/**/rollout-*.jsonl`) et de Claude Code
  (`~/.claude/projects/**/*.jsonl`).
- Regroupe chaque session avec ses sous-agents.
- Tout reste local : pas de réseau, pas de compte, aucune dépendance. Python 3.10+.

## Installer

```bash
pipx install git+https://github.com/AdamDjo/whereburn
# ou, depuis une copie du dépôt :
python -m whereburn
```

## Utiliser

```bash
whereburn                     # la session la plus coûteuse des 7 derniers jours
whereburn --date 2026-01-02   # les sessions de ce jour-là
whereburn --top 3             # explique les 3 sessions les plus coûteuses
whereburn --source codex      # seulement Codex (ou : claude)
whereburn chemin/des/logs     # lit les fichiers ou dossiers donnés
whereburn --json              # sortie pour un programme
```

## Les causes expliquées

| Cause | Ce qui se passe | Correction proposée |
| --- | --- | --- |
| Conversation longue | Chaque étape renvoie tout l'historique | Une session par étape ; repartir après ~100 k tokens |
| Sous-agents lourds | Ils lisent des pages entières et répondent long | Consigne courte, petite tâche, réponse de ~10 lignes |
| Grosses sorties d'outils | Une sortie énorme reste dans l'historique et est relue à chaque étape | Couper à la source (head, grep, taille max), passer par un fichier |
| Attente active | Chaque « c'est fini ? » est un appel complet au modèle | Lancer les longues tâches dans un terminal qui prévient à la fin |
| Images | Les images en taille réelle restent dans l'historique | Réduire à ~1000 px, faire des planches |

## Comment les chiffres sont estimés

- Les totaux et les tailles de contexte viennent directement des journaux.
- La taille des sorties d'outils est estimée à 4 caractères par token. Coût de relecture =
  taille x nombre d'appels au modèle faits ensuite.
- Les causes se recoupent : elles ne s'additionnent pas, elles montrent quoi corriger d'abord.
- L'entrée en cache coûte moins cher, mais elle est quand même envoyée au modèle et compte
  souvent dans les limites d'usage.

## Licence

MIT
