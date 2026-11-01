# Asset Manager

> VFX Pipeline Asset Management System — Multi-DCC Support

[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11-blue)](https://www.python.org)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)](#contributing)

**Asset Manager** is a layered asset management system built for VFX and animation pipelines, with native support for **Houdini**, **Maya**, and **Nuke**. It establishes project context via launcher-injected environment variables and loads the UI on demand from within the DCC environment.

> ⚠️ **Status**: Active development. Core architecture is finalized; implementation is underway phase by phase.

---

## ✨ Features

- **Multi-DCC** — Unified plugin architecture (`DCCPluginInterface`) for Houdini, Maya, Nuke, and beyond
- **Layered Architecture** — DCC Adapters → UI → Core → DAL → Database with strict inward dependency rules
- **Launcher Integration** — Project context (Show / Sequence / Shot) injected via environment variables, no hard-coded paths
- **On-Demand UI** — Registers DCC menu items at startup but only loads the Asset Manager UI when the user clicks
- **PostgreSQL Backend** — Relational models with JSONB for flexible asset metadata, GIN indexes for performance
- **Version Tracking** — Full asset version history with published / approved / deprecated lifecycle states
- **Auto-Discovery** — `PluginRegistry` detects the current DCC environment and lazy-imports third-party modules

---

## 🏗️ Architecture Overview

```
┌────────────────────────────────────────────────────────────┐
│                    DCC Adapters Layer                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │ Houdini  │  │   Maya   │  │   Nuke   │  │  Katana  │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘   │
├────────────────────────────────────────────────────────────┤
│                      UI Layer (PySide6)                      │
│          Asset Browser · Preview · Import Dialog            │
├────────────────────────────────────────────────────────────┤
│                    Core Business Layer                       │
│         Asset Service · Search Service · Import Service     │
├────────────────────────────────────────────────────────────┤
│                  Data Access Layer (Repository)              │
│         AssetRepo · ShowRepo · UserRepo · BaseRepo          │
├────────────────────────────────────────────────────────────┤
│                    Database (PostgreSQL 14+)                  │
└────────────────────────────────────────────────────────────┘
```

### Dependency Direction

```
DCC Adapters → UI → Core → DAL → Database
     ↑
     └──── Config (global config) ─────────┘
```

---

## 🧰 Tech Stack

| Layer | Technology | Notes |
|-------|-----------|-------|
| UI | PySide6 | Qt for Python, cross-platform desktop UI |
| ORM | SQLAlchemy 2.0 | Modern async support, flexible query building |
| Database | PostgreSQL 14+ | JSONB for flexible asset metadata |
| Migrations | Scripted (idempotent) | `scripts/migrate_*.py` — reversible, self-verifying; Alembic is declared but unused |
| Config | Pydantic Settings | Type-safe environment variable parsing |
| Logging | structlog | Structured logging for easy querying |
| Testing | pytest | Unit + integration test coverage |
| Typing | mypy (strict) | Full static type checking |

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- PostgreSQL 14+
- (Optional) Houdini / Maya / Nuke

### Installation

```bash
# Clone the repository
git clone https://github.com/your-org/asset-manager.git
cd asset-manager

# Create a virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -e .
```

### Configuration

Copy the environment template and fill in your values:

```bash
cp .env.example .env
```

Key configuration variables:

| Variable | Description | Example |
|----------|-------------|---------|
| `DB_HOST` | Database host | `localhost` |
| `DB_PORT` | Database port | `5432` |
| `DB_NAME` | Database name | `asset_manager` |
| `DB_USER` | Database user | `asset_user` |
| `DB_PASSWORD` | Database password | — |

### Database Setup

```bash
# Create the database
createdb asset_manager

# Run migrations
alembic upgrade head
```

### Verify Installation

```bash
python -m asset_manager --info
```

---

## 📖 Usage

### Launcher Integration

The launcher sets environment variables before starting a DCC application. Asset Manager reads them automatically to establish the project context:

```bash
export PROJECT_ROOT=/jobs/vfx001
export PUBLISH_ROOT=/jobs/vfx001/publish
export SHOW=projectA
export SEQ=seq001
export SHOT=shot001

# Launch DCC (Houdini / Maya / Nuke)
houdini
```

### Inside a DCC

Access Asset Manager through the **Asset Manager** menu:

1. After launching the DCC, an **Asset Manager** menu appears in the menu bar
2. Click it to open the Asset Manager UI
3. Browse, search, and import assets for the current project

> If no project environment is detected, Asset Manager runs in standalone mode with configuration and connectivity options only.

### CLI

```bash
# Show version
python -m asset_manager --version

# Show environment info
python -m asset_manager --info

# Specify DCC type
python -m asset_manager --dcc houdini
```

---

## 📁 Project Structure

```
asset_manager/
├── plan/                           # Architecture design & implementation plan
├── src/asset_manager/
│   ├── config/                     # Configuration (Pydantic Settings)
│   ├── core/                       # Core business logic
│   │   ├── models/                 # Domain models
│   │   └── services/               # Business services
│   ├── dal/                        # Data Access Layer
│   │   ├── repositories/           # Repository pattern
│   │   └── migrations/             # Alembic database migrations
│   ├── plugins/                    # DCC plugins
│   │   ├── houdini/
│   │   ├── maya/
│   │   └── nuke/
│   ├── ui/                         # PySide6 interface
│   │   ├── widgets/                # Custom widgets
│   │   ├── dialogs/                # Dialogs
│   │   └── styles/                 # Themes
│   └── utils/                      # Utility functions
├── tests/                          # Tests
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── config/                         # Runtime configuration
└── docs/                           # Documentation
```

---

## 🗄️ Database Schema

The core table hierarchy follows VFX industry conventions: **Show → Sequence → Shot → Asset → Version**

| Table | Description |
|-------|-------------|
| `shows` | Project / Show |
| `sequences` | Sequences |
| `shots` | Shots |
| `assets` | Assets (with JSONB metadata) |
| `asset_versions` | Asset version history |

See [`plan/asset_manager_rebuild.md`](plan/asset_manager_rebuild.md) for the full ER diagram and DDL.

---

## 🧪 Testing

```bash
# Run all tests
pytest

# Run unit tests
pytest tests/unit/

# Run integration tests (requires database)
pytest tests/integration/

# Test with coverage
pytest --cov=asset_manager
```

### Code Quality

```bash
# Format
black src/ tests/

# Sort imports
isort src/ tests/

# Type check
mypy src/

# Lint
ruff check src/
```

---

## 🤝 Contributing

Contributions are welcome! Please follow this process:

1. Fork the repository
2. Create a feature branch (`git checkout -b feat/amazing-feature`)
3. Commit your changes (`git commit -m 'feat: add amazing feature'`)
4. Push to the branch (`git push origin feat/amazing-feature`)
5. Open a Pull Request

### Guidelines

- Formatting: Black (line-length 88)
- Import sorting: isort (Black profile)
- Type checking: mypy strict mode
- Commit messages: [Conventional Commits](https://www.conventionalcommits.org/)

---

## ⚖️ License

[MIT](LICENSE)

---

## 🙏 Acknowledgements

- Follows the VFX Reference Platform industry standards
- Inspired by various open-source VFX pipeline systems
