# 🧾 Facturo — Gestion de facturation & comptabilité

Application Django moderne de gestion de factures, devis et clients.  
Design sombre et raffiné avec DaisyUI + HTMX pour une expérience fluide sans rechargement de page.

---

## ✨ Fonctionnalités

- **Dashboard** avec KPIs en temps réel (refresh automatique HTMX toutes les 30s)
- **Factures** — création, édition, suivi statut, gestion des paiements
- **Devis** — création, conversion automatique en facture
- **Clients** — fiche complète avec historique et solde
- **Lignes de facturation** ajoutées/supprimées dynamiquement (HTMX, sans rechargement)
- **Calculs 100% côté serveur** — TVA, HT, TTC, remises via `@property` Python
- **Aucune donnée sensible côté frontend** — IBAN/SIRET jamais en JSON public
- **Marquage automatique** des factures en retard
- **Paramètres entreprise** — logo, IBAN, préfixes, pied de page

---

## 🚀 Installation

```bash
# 1. Créer un environnement virtuel
python -m venv venv
source venv/bin/activate   # Windows : venv\Scripts\activate

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. Créer la base de données
python manage.py migrate

# 4. Charger les données de démonstration (optionnel)
python manage.py seed_data

# 5. Lancer le serveur
python manage.py runserver
```

Accès : http://localhost:8000  
Identifiants démo : **demo / demo1234**

---

## 🏗️ Stack technique

| Composant       | Technologie              |
|-----------------|--------------------------|
| Backend         | Django 5.1               |
| Interactivité   | HTMX 2.x                 |
| UI              | DaisyUI 5 + Tailwind CSS |
| Icônes          | Lucide Icons             |
| Graphiques      | Chart.js 4               |
| Fichiers statiq.| WhiteNoise               |
| Base de données | SQLite (dev) / PostgreSQL |

---

## 📂 Structure

```
facturo/
├── facturo/          # Config Django (settings, urls, wsgi)
├── core/             # App principale
│   ├── models.py     # Modèles avec calculs @property
│   ├── views.py      # Vues HTMX-ready, logique métier
│   ├── forms.py      # Formulaires DaisyUI
│   ├── urls.py       # Routes
│   ├── context_processors.py
│   ├── templatetags/core_tags.py   # Filtre |currency
│   └── management/commands/seed_data.py
├── templates/
│   ├── base.html          # Layout sidebar
│   ├── dashboard.html     # KPIs + Charts
│   ├── auth/login.html
│   ├── invoices/          # list, detail, form, confirm_delete
│   ├── quotes/            # list, detail, form
│   ├── clients/           # list, detail, form
│   ├── settings/          # company.html
│   └── partials/          # Fragments HTMX
│       ├── stats_cards.html
│       ├── invoice_table.html
│       ├── invoice_items.html
│       ├── invoice_status_badge.html
│       ├── quote_table.html
│       ├── quote_items.html
│       ├── quote_status_badge.html
│       └── client_table.html
└── manage.py
```

---

## 🔒 Sécurité & bonnes pratiques

- Tous les calculs financiers dans des `@property` Python (jamais dans les templates)
- Protection CSRF sur tous les formulaires et requêtes HTMX
- `hx-headers` avec CSRF token injecté au niveau du `<body>`
- Aucune donnée sensible (IBAN, SIRET) exposée via des endpoints JSON publics
- Vues protégées par `@login_required`
- Isolation multi-tenant : chaque entreprise ne voit que ses données

---

## 🛠️ Passer en production

```bash
# Variables d'environnement (.env)
SECRET_KEY=votre-clé-secrète-très-longue
DEBUG=False
ALLOWED_HOSTS=votre-domaine.com

# Base PostgreSQL (recommandé)
DATABASE_URL=postgres://user:pass@localhost/facturo

# Collecter les fichiers statiques
python manage.py collectstatic
```

---

## 📸 Pages disponibles

| URL                    | Description                  |
|------------------------|------------------------------|
| `/`                    | Dashboard avec graphiques    |
| `/factures/`           | Liste des factures           |
| `/factures/nouveau/`   | Créer une facture            |
| `/factures/<pk>/`      | Détail + lignes + paiements  |
| `/devis/`              | Liste des devis              |
| `/devis/<pk>/facturer/`| Convertir devis en facture   |
| `/clients/`            | Grille clients               |
| `/clients/<pk>/`       | Fiche client complète        |
| `/parametres/`         | Paramètres entreprise        |
| `/connexion/`          | Login                        |
