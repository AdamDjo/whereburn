# whereburn

**Ta session de code avec l'IA a brûlé des millions de tokens. whereburn te dit pourquoi, et quoi changer.**

![whereburn qui explique une session des faux journaux de test](docs/screenshot.svg)

Lit les journaux que Codex et Claude Code gardent déjà sur ton ordinateur. Tout reste local,
aucune dépendance, Python 3.10+. [Read in English](README.md)

## Installer

```bash
pipx install git+https://github.com/AdamDjo/whereburn
```

## Utiliser

```bash
whereburn                     # explique ta session la plus coûteuse des 7 derniers jours
whereburn --date 2026-01-02   # les sessions de ce jour-là
whereburn --rules             # des règles à coller dans AGENTS.md ou CLAUDE.md
```

## whereburn et ccusage

ccusage te dit combien. whereburn te dit pourquoi, et quoi changer.
Les deux vont très bien ensemble : ccusage pour suivre la dépense, whereburn pour trouver les causes et les corriger.

<details>
<summary>Ce qui est mesuré, les causes, et comment les chiffres sont estimés</summary>

### Journaux lus

- Codex : `$CODEX_HOME/sessions/**/rollout-*.jsonl` (par défaut `~/.codex/sessions`).
- Claude Code : `~/.claude/projects/**/*.jsonl` (ou `$CLAUDE_CONFIG_DIR/projects`).
- Chaque session est regroupée avec ses sous-agents.

### Mesuré pour chaque session et chaque sous-agent

- Tokens envoyés au modèle (et la part venue du cache), tokens écrits en retour.
- Appels au modèle, pic de contexte, actions (appels d'outils).
- Les plus grosses sorties d'outils, et combien d'appels suivants les ont relues.
- Attente active (`wait`, `sleep`, vérifications), images vues et combien en taille réelle.

### Les causes expliquées

| Cause | Ce qui se passe | Correction |
| --- | --- | --- |
| Conversation longue | Chaque étape renvoie tout l'historique | Une session par étape ; repartir après ~100 k tokens |
| Sous-agents lourds | Ils lisent des pages entières et répondent long | Consigne courte, petite tâche, réponse de ~10 lignes |
| Grosses sorties d'outils | Une sortie énorme reste dans l'historique et est relue à chaque étape | Couper à la source (head, grep, taille max), passer par un fichier |
| Attente active | Chaque « c'est fini ? » est un appel complet au modèle | Lancer les longues tâches dans un terminal qui prévient à la fin |
| Images | Les images en taille réelle restent dans l'historique | Réduire à ~1000 px, faire des planches |

### Comment les chiffres sont estimés

- Les totaux et les tailles de contexte viennent directement des journaux.
- La taille des sorties d'outils est estimée à 4 caractères par token. Coût de relecture =
  taille x nombre d'appels au modèle faits ensuite.
- Une image compte 1 500 tokens, 3 000 en taille réelle.
- Les causes se recoupent : elles ne s'additionnent pas, elles montrent quoi corriger d'abord.
- L'entrée en cache coûte moins cher, mais elle est quand même envoyée au modèle et compte
  souvent dans les limites d'usage.

### Toutes les options

```bash
whereburn --top 3             # explique les 3 sessions les plus coûteuses
whereburn --source codex      # seulement Codex (ou : claude)
whereburn --days 30           # regarder plus loin (0 = tout)
whereburn chemin/des/logs     # lit les fichiers ou dossiers donnés
whereburn --json              # sortie pour un programme
```

### Développement

```bash
python -m unittest discover -s tests   # tests sur de petits faux journaux (tests/fixtures)
python docs/make-screenshot.py         # régénère docs/screenshot.svg à partir des faux journaux
```

Ne jamais committer de vrais journaux : ils contiennent tes prompts, chemins et fichiers.
Exemple complet : [docs/sample-report.txt](docs/sample-report.txt).

</details>

## Licence

MIT
