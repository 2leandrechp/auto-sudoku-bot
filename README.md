# 🧩 Auto-Sudoku Bot

Bot qui résout automatiquement les grilles de Sudoku sur [sudoku.com/fr](https://sudoku.com/fr).

## Installation

```bash
# 1. Installer les dépendances Python
pip3 install -r requirements.txt

# 2. Installer le navigateur Chromium pour Playwright
python3 -m playwright install chromium
```

## Utilisation

```bash
python3 sudoku_bot.py
```

Le bot vous demandera de choisir un niveau :

| # | Niveau | Difficulté |
|---|--------|-----------|
| 1 | Facile | ⭐ |
| 2 | Moyen | ⭐⭐ |
| 3 | Difficile | ⭐⭐⭐ |
| 4 | Expert | ⭐⭐⭐⭐ |
| 5 | Maître | ⭐⭐⭐⭐⭐ |

Le navigateur s'ouvrira, chargera la grille, la résoudra, et remplira automatiquement toutes les cases !

## Comment ça marche ?

1. **Capture** — Intercepte la réponse API du site pour obtenir la grille
2. **Résolution** — Algorithme de backtracking (résolution instantanée)
3. **Remplissage** — Clique sur chaque case vide et tape le bon chiffre
