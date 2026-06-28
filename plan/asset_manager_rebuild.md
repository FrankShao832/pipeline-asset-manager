# Asset Manager 重构计划

## 项目概述

基于 VFX 管线最佳实践，重构一个通用、可扩展、多 DCC 支持的资产管理系统。

**目标**: 支持 Houdini、Maya、Nuke 等 DCC 软件，使用 PostgreSQL 数据库，采用分层架构设计。

**新项目路径**: `/Volumes/Dev/dev_pipeline/asset_manager`

---

## 架构设计原则

### 1. 分层架构 (Layered Architecture)

```
┌────────────────────────────────────────────────────────────┐
│                    DCC Adapters Layer                       
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐    │
│  │ Houdini  │  │  Maya    │  │  Nuke    │  │  Katana  │    │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘    │
└───────┼─────────────┼─────────────┼─────────────┼──────────┘
        │             │             │             │
        └─────────────┴──────┬──────┴─────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────┐
│                      UI Layer (PySide6)                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ Main Window  │  │ Asset Browser│  │  Preview     │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└────────────────────────────┬────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────┐
│                    Core Business Layer                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │Asset Service │  │Search Service│  │Import Service│       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└────────────────────────────┬────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────┐
│                  Data Access Layer (DAL)                     │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              Repository Pattern                      │    │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐    │    │
│  │  │  AssetRepo │  │  ShowRepo  │  │  UserRepo  │    │    │
│  │  └────────────┘  └────────────┘  └────────────┘    │    │
│  └─────────────────────────────────────────────────────┘    │
└────────────────────────────┬────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────┐
│                    Database Layer                            │
│                   PostgreSQL 14+                             │
└─────────────────────────────────────────────────────────────┘
```

### 2. 依赖方向

```
DCC Adapters → UI → Core → DAL → Database
     ↑                                      
     └──────── Config (全局配置) ───────────┘
```

**原则**: 依赖只能向内指向，禁止反向依赖。

### 3. 插件化设计

每个 DCC 作为独立插件，实现统一接口：

```python
class DCCPluginInterface(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def get_version(self) -> str: ...

    @abstractmethod
    def is_available(self) -> bool: ...

    @abstractmethod
    def import_asset(self, asset_path: str, options: dict) -> bool: ...

    @abstractmethod
    def get_scene_info(self) -> SceneInfo: ...

    @abstractmethod
    def generate_thumbnail(self, output_path: str) -> bool: ...

    @abstractmethod
    def register_menu(self) -> None: ...

    @abstractmethod
    def launch_ui(self, context: VFXContext) -> None: ...
```

### 4. 启动器 + 环境变量架构

资产管理器通过启动器注入项目上下文，按需启动 UI：

```
┌─────────────────────────────────────────────────────────────────┐
│                        LAUNCHER                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ 选择 Show → Sequence → Shot → DCC (Houdini/Maya/Nuke)     │ │
│  └────────────────────────────────────────────────────────────┘ │
│                             ↓                                    │
│                    设置环境变量                                   │
│  PROJECT_ROOT=/jobs/vfx001  SHOW=projectA  SHOT=shot001        │
│                             ↓                                    │
│                    启动 DCC 软件                                  │
└─────────────────────────────┬───────────────────────────────────┘
                              ↓
┌──────────────────────────────────────────────────────────────────┐
│                        DCC 软件内部                               │
│                             ↓                                    │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │             Asset Manager (通过插件加载)                     │ │
│  │                                                             │ │
│  │  1. 读取环境变量 → 建立 VFXContext                          │ │
│  │  2. 检测 DCC 类型 → 加载对应插件 (延迟导入)                   │ │
│  │  3. 注册菜单项 (用户点击前不启动 UI)                          │ │
│  │  4. 用户点击菜单 → 启动资产管理器 UI                          │ │
│  └────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────┘
```

#### 启动流程

```
┌─────────────────────────────────────────────────────────────┐
│              插件初始化 (is_available 检测)                    │
│                                                              │
│  hou/maya/nuke 模块存在?                                      │
│         ↓ yes                                                │
│  注册菜单项到 DCC                                              │
│         ↓                                                    │
│  用户点击 "Asset Manager" 菜单                                 │
│         ↓                                                    │
│  读取环境变量 → VFXContext.from_env()                         │
│         ↓                                                    │
│  启动资产管理器 UI (延迟加载，按需)                             │
└─────────────────────────────────────────────────────────────┘
```

#### 环境变量优先级

| 优先级 | 来源 | 说明 |
|--------|------|------|
| 1 | 命令行参数 | `--project`, `--shot` |
| 2 | 环境变量 | 启动器设置 (SHOW/SHOT/SEQ) |
| 3 | 配置文件 | 本地开发 |

### 5. VFXContext 设计

```python
# src/asset_manager/core/models/context.py
from dataclasses import dataclass
from typing import Optional, ClassVar
from enum import Enum
import os


class DCCType(Enum):
    HOUDINI = "houdini"
    MAYA = "maya"
    NUKE = "nuke"


@dataclass
class VFXContext:
    """VFX 项目上下文 - 由启动器注入"""

    project_root: str
    publish_root: str
    show: str
    sequence: Optional[str] = None
    shot: Optional[str] = None
    dcc_type: Optional[DCCType] = None

    @classmethod
    def from_env(cls) -> "VFXContext":
        """从环境变量构建上下文"""
        dcc_str = os.getenv("AM_DCC_TYPE")
        dcc_type = DCCType(dcc_str) if dcc_str else None

        return cls(
            project_root=os.getenv("PROJECT_ROOT", ""),
            publish_root=os.getenv("PUBLISH_ROOT", ""),
            show=os.getenv("SHOW", ""),
            sequence=os.getenv("SEQ"),
            shot=os.getenv("SHOT"),
            dcc_type=dcc_type,
        )

    @property
    def asset_search_path(self) -> str:
        """资产搜索路径"""
        if self.shot:
            return f"{self.publish_root}/{self.show}/{self.sequence}/{self.shot}"
        elif self.sequence:
            return f"{self.publish_root}/{self.show}/{self.sequence}"
        return f"{self.publish_root}/{self.show}"

    @property
    def is_valid(self) -> bool:
        """验证上下文是否完整"""
        return bool(self.project_root and self.show)
```

---

## 技术栈选型

| 层级 | 技术 | 版本 | 说明 |
|------|------|------|------|
| UI | PySide6 | 6.x | Qt for Python，跨平台 |
| ORM | SQLAlchemy | 2.0 | 现代异步支持 |
| 数据库 | PostgreSQL | 14+ | JSONB 支持灵活元数据 |
| 迁移 | Alembic | 最新 | 数据库版本管理 |
| 配置 | Pydantic Settings | 2.x | 类型安全的环境变量 |
| 日志 | structlog | 最新 | 结构化日志 |
| 测试 | pytest | 最新 | 单元测试 + 集成测试 |
| 类型 | mypy | 最新 | 静态类型检查 |

---

## 项目目录结构

```
asset_manager/
├── plan/                           # 项目计划和文档
│   └── asset_manager_rebuild.md   # 本文件
│
├── src/                           # 源代码
│   └── asset_manager/
│       ├── __init__.py
│       ├── __main__.py            # 入口点
│       ├── version.py             # 版本信息
│       │
│       ├── core/                  # 核心业务逻辑
│       │   ├── __init__.py
│       │   ├── models/            # 领域模型 (Pydantic)
│       │   │   ├── __init__.py
│       │   │   ├── asset.py       # Asset 模型
│       │   │   ├── show.py        # Show/Seq/Shot 模型
│       │   │   ├── user.py        # User 模型
│       │   │   └── context.py     # VFXContext 模型
│       │   │
│       │   ├── services/          # 业务服务
│       │   │   ├── __init__.py
│       │   │   ├── asset_service.py
│       │   │   ├── search_service.py
│       │   │   └── import_service.py
│       │   │
│       │   └── exceptions.py      # 自定义异常
│       │
│       ├── dal/                   # 数据访问层
│       │   ├── __init__.py
│       │   ├── database.py        # 数据库连接管理
│       │   ├── repositories/      # 仓库模式
│       │   │   ├── __init__.py
│       │   │   ├── base.py        # 仓库基类
│       │   │   ├── asset_repo.py
│       │   │   ├── show_repo.py
│       │   │   └── user_repo.py
│       │   │
│       │   └── migrations/        # Alembic 迁移
│       │       ├── alembic.ini
│       │       ├── env.py
│       │       └── versions/
│       │
│       ├── ui/                    # UI 层
│       │   ├── __init__.py
│       │   ├── main_window.py     # 主窗口
│       │   ├── widgets/           # 自定义组件
│       │   │   ├── __init__.py
│       │   │   ├── asset_browser.py
│       │   │   ├── asset_table.py
│       │   │   ├── preview_widget.py
│       │   │   ├── filter_panel.py
│       │   │   └── status_bar.py
│       │   │
│       │   ├── dialogs/           # 对话框
│       │   │   ├── __init__.py
│       │   │   ├── import_dialog.py
│       │   │   ├── settings_dialog.py
│       │   │   └── about_dialog.py
│       │   │
│       │   └── styles/            # UI 样式
│       │       ├── __init__.py
│       │       └── dark_theme.qss
│       │
│       ├── plugins/               # DCC 插件
│       │   ├── __init__.py
│       │   ├── base.py            # 插件基类
│       │   ├── registry.py        # 插件注册表
│       │   ├── houdini/           # Houdini 插件
│       │   │   ├── __init__.py
│       │   │   ├── plugin.py
│       │   │   └── utils.py
│       │   ├── maya/              # Maya 插件
│       │   │   ├── __init__.py
│       │   │   ├── plugin.py
│       │   │   └── utils.py
│       │   └── nuke/              # Nuke 插件
│       │       ├── __init__.py
│       │       ├── plugin.py
│       │       └── utils.py
│       │
│       ├── config/                # 配置管理
│       │   ├── __init__.py
│       │   ├── settings.py        # Pydantic Settings
│       │   └── default.yaml       # 默认配置
│       │
│       └── utils/                 # 工具函数
│           ├── __init__.py
│           ├── logging.py         # 日志配置
│           ├── validators.py      # 验证器
│           └── path_utils.py      # 路径处理
│
├── tests/                         # 测试
│   ├── __init__.py
│   ├── conftest.py               # pytest 配置
│   ├── unit/                     # 单元测试
│   │   ├── test_models.py
│   │   ├── test_services.py
│   │   └── test_repositories.py
│   ├── integration/              # 集成测试
│   │   └── test_database.py
│   └── fixtures/                 # 测试数据
│       └── sample_assets.py
│
├── docs/                          # 文档
│   ├── architecture.md           # 架构文档
│   ├── api.md                    # API 文档
│   └── deployment.md             # 部署指南
│
├── scripts/                       # 工具脚本
│   ├── init_database.py          # 数据库初始化
│   └── run_tests.py              # 测试运行
│
├── config/                        # 运行时配置
│   ├── development.yaml
│   ├── production.yaml
│   └── dcc/                      # DCC 特定配置
│       ├── houdini.yaml
│       ├── maya.yaml
│       └── nuke.yaml
│
├── pyproject.toml                # 项目配置
├── requirements.txt              # 依赖
├── requirements-dev.txt          # 开发依赖
├── README.md                     # 项目说明
└── .env.example                  # 环境变量示例
```

---

## 数据库设计

### ER 图

```
┌─────────────┐       ┌─────────────┐       ┌─────────────┐
│   shows     │       │  sequences  │       │    shots    │
├─────────────┤       ├─────────────┤       ├─────────────┤
│ id (PK)     │◄──────┤ id (PK)     │◄──────┤ id (PK)     │
│ name (UQ)   │       │ show_id(FK) │       │ seq_id (FK) │
│ code        │       │ name        │       │ name        │
│ description │       │ code        │       │ code        │
│ created_at  │       │ description │       │ description │
└─────────────┘       │ created_at  │       │ created_at  │
                      └─────────────┘       └──────┬──────┘
                                                   │
                                                   │
                          ┌────────────────────────┘
                          │
                          ▼
                   ┌─────────────┐
                   │   assets    │
                   ├─────────────┤
                   │ id (PK)     │
                   │ shot_id(FK) │
                   │ version_id  │◄──────────┐
                   │ name        │           │
                   │ type        │           │
                   │ status      │           │
                   │ file_path   │           │
                   │ thumbnail   │           │
                   │ metadata    │ (JSONB)   │
                   │ created_by  │           │
                   │ created_at  │           │
                   └─────────────┘           │
                                             │
                          ┌──────────────────┘
                          │
                          ▼
                   ┌─────────────┐
                   │   versions  │
                   ├─────────────┤
                   │ id (PK)     │
                   │ asset_id(FK)│
                   │ version_num │
                   │ file_path   │
                   │ note        │
                   │ created_by  │
                   │ created_at  │
                   └─────────────┘
```

### 核心表结构

```sql
-- 项目表
CREATE TABLE shows (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    code VARCHAR(20) NOT NULL,
    description TEXT,
    root_path TEXT NOT NULL,
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 场次表
CREATE TABLE sequences (
    id SERIAL PRIMARY KEY,
    show_id INTEGER REFERENCES shows(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    code VARCHAR(20) NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(show_id, name)
);

-- 镜头表
CREATE TABLE shots (
    id SERIAL PRIMARY KEY,
    sequence_id INTEGER REFERENCES sequences(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    code VARCHAR(20) NOT NULL,
    description TEXT,
    frame_start INTEGER,
    frame_end INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(sequence_id, name)
);

-- 资产表
CREATE TABLE assets (
    id SERIAL PRIMARY KEY,
    shot_id INTEGER REFERENCES shots(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    asset_type VARCHAR(50) NOT NULL,  -- model, texture, animation, etc.
    dcc_type VARCHAR(50) NOT NULL,    -- houdini, maya, nuke
    status VARCHAR(20) DEFAULT 'published',  -- published, approved, deprecated
    version INTEGER DEFAULT 1,
    file_path TEXT NOT NULL,
    thumbnail_path TEXT,
    metadata JSONB DEFAULT '{}',  -- DCC 特定元数据
    publish_note TEXT,
    feedback_note TEXT,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 版本历史表
CREATE TABLE asset_versions (
    id SERIAL PRIMARY KEY,
    asset_id INTEGER REFERENCES assets(id) ON DELETE CASCADE,
    version_num INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    thumbnail_path TEXT,
    publish_note TEXT,
    created_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(asset_id, version_num)
);

-- 索引优化
CREATE INDEX idx_assets_shot ON assets(shot_id);
CREATE INDEX idx_assets_type ON assets(asset_type);
CREATE INDEX idx_assets_dcc ON assets(dcc_type);
CREATE INDEX idx_assets_status ON assets(status);
CREATE INDEX idx_assets_metadata ON assets USING GIN (metadata);
```

---

## 核心代码示例

### 1. 配置管理 (Pydantic Settings)

```python
# src/asset_manager/config/settings.py
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class DatabaseSettings(BaseSettings):
    host: str = Field(default="localhost", alias="DB_HOST")
    port: int = Field(default=5432, alias="DB_PORT")
    name: str = Field(default="asset_manager", alias="DB_NAME")
    user: str = Field(default="asset_user", alias="DB_USER")
    password: str = Field(default="", alias="DB_PASSWORD")
    
    class Config:
        env_prefix = ""


class DCCSettings(BaseSettings):
    houdini_enabled: bool = Field(default=True, alias="DCC_HOUDINI_ENABLED")
    maya_enabled: bool = Field(default=True, alias="DCC_MAYA_ENABLED")
    nuke_enabled: bool = Field(default=True, alias="DCC_NUKE_ENABLED")


class Settings(BaseSettings):
    app_name: str = "Asset Manager"
    version: str = "2.0.0"
    debug: bool = Field(default=False, alias="DEBUG")
    
    database: DatabaseSettings = DatabaseSettings()
    dcc: DCCSettings = DCCSettings()
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
```

### 2. 数据库模型 (SQLAlchemy)

```python
# src/asset_manager/dal/models.py
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime

Base = declarative_base()


class Show(Base):
    __tablename__ = "shows"
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    code = Column(String(20), nullable=False)
    description = Column(Text)
    root_path = Column(Text, nullable=False)
    status = Column(String(20), default="active")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    sequences = relationship("Sequence", back_populates="show")


class Asset(Base):
    __tablename__ = "assets"
    
    id = Column(Integer, primary_key=True)
    shot_id = Column(Integer, ForeignKey("shots.id"))
    name = Column(String(255), nullable=False)
    asset_type = Column(String(50), nullable=False)
    dcc_type = Column(String(50), nullable=False)
    status = Column(String(20), default="published")
    version = Column(Integer, default=1)
    file_path = Column(Text, nullable=False)
    thumbnail_path = Column(Text)
    metadata = Column(JSON, default=dict)
    publish_note = Column(Text)
    feedback_note = Column(Text)
    created_by = Column(String(100))
    updated_by = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    shot = relationship("Shot", back_populates="assets")
```

### 3. 仓库模式

```python
# src/asset_manager/dal/repositories/base.py
from abc import ABC, abstractmethod
from typing import TypeVar, Generic, List, Optional
from sqlalchemy.orm import Session

T = TypeVar("T")


class BaseRepository(ABC, Generic[T]):
    def __init__(self, session: Session):
        self._session = session
    
    @abstractmethod
    def get_by_id(self, id: int) -> Optional[T]: ...
    
    @abstractmethod
    def get_all(self) -> List[T]: ...
    
    @abstractmethod
    def create(self, entity: T) -> T: ...
    
    @abstractmethod
    def update(self, entity: T) -> T: ...
    
    @abstractmethod
    def delete(self, id: int) -> bool: ...


# src/asset_manager/dal/repositories/asset_repo.py
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_
from .base import BaseRepository
from ..models import Asset


class AssetRepository(BaseRepository[Asset]):
    def __init__(self, session: Session):
        super().__init__(session)
    
    def get_by_id(self, id: int) -> Optional[Asset]:
        return self._session.query(Asset).filter(Asset.id == id).first()
    
    def get_by_shot(self, shot_id: int) -> List[Asset]:
        return self._session.query(Asset).filter(Asset.shot_id == shot_id).all()
    
    def search(self, show: str, seq: str, shot: str, 
               dcc_type: Optional[str] = None) -> List[Asset]:
        query = self._session.query(Asset).join(Asset.shot).join(Shot.sequence).join(Sequence.show)
        query = query.filter(
            and_(
                Show.name == show,
                Sequence.name == seq,
                Shot.name == shot
            )
        )
        if dcc_type:
            query = query.filter(Asset.dcc_type == dcc_type)
        return query.all()
    
    def create(self, asset: Asset) -> Asset:
        self._session.add(asset)
        self._session.commit()
        self._session.refresh(asset)
        return asset
    
    def update(self, asset: Asset) -> Asset:
        self._session.commit()
        self._session.refresh(asset)
        return asset
    
    def delete(self, id: int) -> bool:
        asset = self.get_by_id(id)
        if asset:
            self._session.delete(asset)
            self._session.commit()
            return True
        return False
```

### 4. DCC 插件基类

```python
# src/asset_manager/plugins/base.py
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, Any
from enum import Enum


class ImportMode(Enum):
    REFERENCE = "reference"
    IMPORT = "import"
    OPEN = "open"


@dataclass
class SceneInfo:
    file_path: Optional[str]
    is_modified: bool
    frame_start: int
    frame_end: int
    fps: float


@dataclass
class AssetInfo:
    name: str
    version: int
    file_path: str
    metadata: Dict[str, Any]


class DCCPluginInterface(ABC):
    """DCC 插件必须实现的接口"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """DCC 名称，如 'houdini', 'maya', 'nuke'"""
        pass
    
    @property
    @abstractmethod
    def version(self) -> str:
        """DCC 版本号"""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """检查当前是否在对应 DCC 环境中运行"""
        pass
    
    @abstractmethod
    def get_scene_info(self) -> SceneInfo:
        """获取当前场景信息"""
        pass
    
    @abstractmethod
    def import_asset(self, asset_path: str, mode: ImportMode = ImportMode.IMPORT,
                     options: Optional[Dict] = None) -> bool:
        """导入资产到当前场景"""
        pass
    
    @abstractmethod
    def generate_thumbnail(self, output_path: str, 
                          width: int = 320, height: int = 180) -> bool:
        """生成当前视图的缩略图"""
        pass
    
    @abstractmethod
    def get_supported_extensions(self) -> list[str]:
        """返回该 DCC 支持的文件扩展名列表"""
        pass
    
    @abstractmethod
    def show_message(self, message: str, title: str = "Info",
                    level: str = "info") -> None:
        """显示消息对话框"""
        pass
```

### 5. Houdini 插件实现

```python
# src/asset_manager/plugins/houdini/plugin.py
import os
from typing import Optional, Dict, Any
from ..base import DCCPluginInterface, SceneInfo, ImportMode


class HoudiniPlugin(DCCPluginInterface):
    def __init__(self):
        self._hou = None
        self._try_import_hou()
    
    def _try_import_hou(self):
        """延迟导入 hou 模块"""
        try:
            import hou
            self._hou = hou
        except ImportError:
            self._hou = None
    
    @property
    def name(self) -> str:
        return "houdini"
    
    @property
    def version(self) -> str:
        if self._hou:
            return self._hou.applicationVersionString()
        return "unknown"
    
    def is_available(self) -> bool:
        return self._hou is not None
    
    def get_scene_info(self) -> SceneInfo:
        if not self._hou:
            raise RuntimeError("Houdini not available")
        
        hip_file = self._hou.hipFile
        return SceneInfo(
            file_path=hip_file.path(),
            is_modified=hip_file.hasUnsavedChanges(),
            frame_start=int(self._hou.playbar.frameRange()[0]),
            frame_end=int(self._hou.playbar.frameRange()[1]),
            fps=self._hou.fps()
        )
    
    def import_asset(self, asset_path: str, mode: ImportMode = ImportMode.IMPORT,
                     options: Optional[Dict] = None) -> bool:
        if not self._hou:
            return False
        
        try:
            ext = os.path.splitext(asset_path)[1].lower()
            
            if ext in ['.hip', '.hipnc']:
                if mode == ImportMode.OPEN:
                    self._hou.hipFile.load(asset_path)
                else:
                    self._hou.hipFile.merge(asset_path)
            elif ext in ['.bgeo', '.bgeo.sc', '.vdb']:
                geo = self._hou.node("/obj").createNode("geo", "imported_geo")
                file_node = geo.createNode("file")
                file_node.parm("file").set(asset_path)
            else:
                self.show_message(f"Unsupported file format: {ext}", level="warning")
                return False
            
            return True
        except Exception as e:
            self.show_message(f"Import failed: {str(e)}", level="error")
            return False
    
    def generate_thumbnail(self, output_path: str,
                          width: int = 320, height: int = 180) -> bool:
        """使用 Houdini 的 flipbook 或 viewport 截图"""
        # 实现略，使用 hou.flipbook or viewport capture
        pass
    
    def get_supported_extensions(self) -> list[str]:
        return ['.hip', '.hipnc', '.bgeo', '.bgeo.sc', '.vdb', '.abc', '.usd']
    
    def show_message(self, message: str, title: str = "Info",
                    level: str = "info") -> None:
        if not self._hou:
            print(f"[{level.upper()}] {title}: {message}")
            return
        
        severity = {
            "info": self._hou.severityType.Message,
            "warning": self._hou.severityType.Warning,
            "error": self._hou.severityType.Error
        }.get(level, self._hou.severityType.Message)
        
        self._hou.ui.displayMessage(message, title=title, severity=severity)
```

### 6. 插件注册表

```python
# src/asset_manager/plugins/registry.py
from typing import Dict, Optional, Type
from .base import DCCPluginInterface


class PluginRegistry:
    """DCC 插件注册表，自动发现并管理插件"""
    
    _plugins: Dict[str, DCCPluginInterface] = {}
    _current_plugin: Optional[DCCPluginInterface] = None
    
    @classmethod
    def register(cls, plugin_class: Type[DCCPluginInterface]) -> None:
        """注册一个插件类"""
        instance = plugin_class()
        cls._plugins[instance.name] = instance
        
        # 自动检测当前环境
        if instance.is_available():
            cls._current_plugin = instance
    
    @classmethod
    def get(cls, name: str) -> Optional[DCCPluginInterface]:
        """获取指定名称的插件"""
        return cls._plugins.get(name)
    
    @classmethod
    def get_current(cls) -> Optional[DCCPluginInterface]:
        """获取当前环境的插件"""
        return cls._current_plugin
    
    @classmethod
    def list_available(cls) -> list[str]:
        """列出所有可用的插件名称"""
        return [name for name, plugin in cls._plugins.items() 
                if plugin.is_available()]
    
    @classmethod
    def auto_register(cls) -> None:
        """自动注册所有内置插件"""
        from .houdini.plugin import HoudiniPlugin
        from .maya.plugin import MayaPlugin
        from .nuke.plugin import NukePlugin
        
        cls.register(HoudiniPlugin)
        cls.register(MayaPlugin)
        cls.register(NukePlugin)
```

---

## 实施阶段

### 阶段 0: 项目基础设施 (Week 1)

**目标**: 搭建项目骨架，建立开发环境

- [x] 创建项目目录结构
- [x] 配置 pyproject.toml
- [x] 设置虚拟环境和依赖（`env/`，Python + PySide6 + psycopg2 等）
- [ ] 配置 pre-commit hooks (black, isort, mypy)
- [x] 初始化 Git 仓库
- [x] 创建 .env.example
- [ ] 搭建 pytest 测试框架

**交付物**:
- 可运行的空项目框架
- CI/CD 基础配置

### 阶段 0.5: 启动器集成设计 (Week 1.5)

**目标**: 设计启动器与资产管理器的集成方案

- [x] 定义环境变量接口 (SHOW/SHOT/SEQ/PROJECT_ROOT/PUBLISH_ROOT)
- [x] 实现 VFXContext 模型
- [x] 设计插件菜单注册机制
- [x] 定义 UI 延迟加载策略

**交付物**:
- VFXContext 模型实现 (`core/models/context.py`)
- 插件接口扩展 (`plugins/base.py`)
- 插件注册表 (`plugins/registry.py`)

### 阶段 1: 核心数据层 (Week 2-3)

**目标**: 实现数据库模型和访问层

- [ ] 设计并创建 SQLAlchemy 模型
- [ ] 配置 Alembic 迁移
- [ ] 实现 Repository 模式
- [ ] 编写数据库连接管理
- [ ] 创建数据库初始化脚本
- [ ] 编写 DAL 单元测试

**交付物**:
- 完整的数据库 Schema
- 可测试的 Repository 层
- 数据库迁移脚本

### 阶段 2: 业务逻辑层 (Week 4-5)

**目标**: 实现核心业务服务

- [ ] 定义领域模型 (Pydantic)
- [ ] 实现 AssetService
- [ ] 实现 SearchService
- [ ] 实现 ImportService
- [ ] 添加业务规则验证
- [ ] 编写 Service 层单元测试

**交付物**:
- 完整的业务逻辑层
- 服务层测试覆盖 >80%

### 阶段 3: DCC 插件框架 (Week 6-7)

**目标**: 实现多 DCC 支持，按需启动 UI

- [x] 扩展插件接口 (新增 register_menu, launch_ui 方法)
- [x] 实现插件注册表 (支持环境变量和模块检测两种方式)
- [x] 实现 VFXContext.from_env() 读取环境变量
- [x] 实现 UI 延迟加载机制
- [ ] 实现 Houdini 插件 (菜单注册、场景信息、资产导入、缩略图)
- [ ] 实现 Maya 插件 (菜单注册、场景信息、资产导入、缩略图)
- [x] 实现 Nuke 插件 (菜单注册、场景信息、资产导入、缩略图)
- [ ] 编写插件测试

**交付物**:
- 可扩展的插件系统
- 按需启动的 UI 机制
- 至少一个完整 DCC 插件实现

### 阶段 4: UI 层 (Week 8-10)

**目标**: 实现用户界面

- [x] 设计 UI 组件架构 — **三分栏布局**（左: 资产表+详情 / 右: 项目导航）
- [x] 实现主窗口（QSplitter 左右分栏 + 状态栏）
- [x] 实现资产浏览器（可排序列: Dept│Who│Date│Status│Name│Ver + 搜索栏）
- [x] 实现资产详情面板（信息字段 + 反馈记录 + 版本历史）
- [x] 实现项目导航（Show▸Seq 下拉 + 可搜索镜头列表）
- [x] Mock 数据层（3 个 Show，资产+反馈+版本数据完整）
- [x] Qt 兼容层（PySide6/PySide2）
- [ ] 实现预览组件（thumbnail/preview）
- [ ] 实现设置对话框
- [x] **集中式样式系统**（参考 Nuke Asset Browser 的 Color/FontSize/Styles 三件套架构）
  - [x] `ui/styles/theme.py` — Color 调色板、FontSize 字体、Styles QSS 构建器、master_stylesheet()
  - [x] 主窗口入口调用 `app.setStyleSheet(master_stylesheet())`
  - [x] 各 Widget 使用 `Styles.xxx()` 替代硬编码样式
  - [x] ProjectNav 部件已应用（combo_box, search_field, h_divider, scroll_area, shot_item, table_header, label_count）
  - [x] AssetBrowser 部件已应用（search_field, h_divider, scroll_area, table_header, table_row, status_color）
  - [x] AssetDetail 部件已应用（label_section, label_subsection, label_field_name/val, h_divider, scroll_area, status_color）
- [ ] UI 集成测试

**交付物**:
- 完整的 PySide6 UI
- 主题系统

### 阶段 5: 集成与测试 (Week 11-12)

**目标**: 系统集成和优化

- [ ] 端到端集成测试
- [ ] 性能测试和优化
- [ ] 错误处理和日志完善
- [ ] 文档编写
- [ ] 部署脚本

**交付物**:
- 可部署的完整系统
- 用户文档

---

## 环境变量配置

环境变量由启动器在启动 DCC 软件时注入，资产管理器读取这些变量建立项目上下文。

### 启动器注入的环境变量

| 变量名 | 说明 | 示例 |
|--------|------|------|
| `PROJECT_ROOT` | 项目根目录 | `/jobs/vfx001` |
| `PUBLISH_ROOT` | 资产发布根目录 | `/jobs/vfx001/publish` |
| `SHOW` | 项目/Show 名称 | `projectA` |
| `SEQ` | 序列/场次名称 | `seq001` |
| `SHOT` | 镜头名称 | `shot001` |
| `AM_DCC_TYPE` | 指定 DCC 类型 (可选) | `houdini` |

### 优先级

```
命令行参数 > 环境变量 (启动器) > 配置文件
```

### .env.example

```bash
# 数据库配置
DB_HOST=localhost
DB_PORT=5432
DB_NAME=asset_manager
DB_USER=asset_user
DB_PASSWORD=your_password

# DCC 启用配置
DCC_HOUDINI_ENABLED=true
DCC_MAYA_ENABLED=true
DCC_NUKE_ENABLED=true

# 应用配置
DEBUG=false
LOG_LEVEL=INFO

# VFX 项目环境 (由启动器注入)
PROJECT_ROOT=/path/to/project
PUBLISH_ROOT=/path/to/publish
SHOW=project_name
SEQ=sequence_name
SHOT=shot_name

# 可选：明确指定 DCC 类型
AM_DCC_TYPE=houdini
```

---

## 依赖管理

```txt
# requirements.txt
# Core
pydantic>=2.0.0
pydantic-settings>=2.0.0
sqlalchemy>=2.0.0
alembic>=1.12.0
psycopg2-binary>=2.9.0

# UI
pyside6>=6.5.0

# Utils
pyyaml>=6.0
structlog>=23.0.0
python-dotenv>=1.0.0

# Optional (DCC specific)
# hou-python-api  # Houdini 内置
# maya-api        # Maya 内置
# nuke-python-api # Nuke 内置
```

```txt
# requirements-dev.txt
-r requirements.txt

# Testing
pytest>=7.4.0
pytest-cov>=4.1.0
pytest-asyncio>=0.21.0
factory-boy>=3.3.0

# Linting
black>=23.0.0
isort>=5.12.0
mypy>=1.5.0
ruff>=0.0.280

# Pre-commit
pre-commit>=3.3.0

# Documentation
mkdocs>=1.5.0
mkdocs-material>=9.0.0
```

---

## 质量标准

### 代码规范
- **格式化**: Black (line length 88)
- **导入排序**: isort
- **类型检查**: mypy (strict mode)
- **代码风格**: Ruff

### 测试要求
- **单元测试覆盖率**: >80%
- **集成测试**: 关键路径覆盖
- **测试命名**: `test_{module}_{scenario}_{expected_result}`

### 文档要求
- **模块文档**: 每个模块必须有 docstring
- **函数文档**: 公共 API 必须有 Args/Returns
- **类型注解**: 所有函数参数和返回值

---

## 风险评估与缓解

| 风险 | 可能性 | 影响 | 缓解措施 |
|------|--------|------|----------|
| DCC API 差异 | 高 | 中 | 抽象接口，充分测试 |
| 数据库迁移失败 | 中 | 高 | 备份策略，回滚脚本 |
| 性能问题 | 中 | 中 | 早期性能测试，索引优化 |
| 团队协作冲突 | 低 | 中 | 明确接口，代码审查 |

---

## 当前进度汇总

| 阶段 | 完成度 | 备注 |
|:----:|:------:|:-----|
| 阶段 0 (基础设施) | ~90% | 目录结构 ✅ pyproject ✅ 虚拟环境 ✅ Git ✅ .env ✅ — 差 pre-commit + pytest |
| 阶段 0.5 (启动器集成) | **100%** ✅ | VFXContext ✅ 插件接口 ✅ 注册表 ✅ 延迟加载 ✅ |
| 阶段 1 (数据层) | 未开始 | |
| 阶段 2 (业务层) | 未开始 | |
| 阶段 3 (DCC 插件) | **~45%** | 接口 ✅ 注册表 ✅ 延迟加载 ✅ Nuke ✅（已部署到 Nuke 15.1/16.0）— Houdini/Maya/测试待做 |
| 阶段 4 (UI) | **~70%** | 所有组件 ✅ Mock 数据 ✅ 集中式样式系统 ✅ — 预览/设置/集成测试待做 |
| 阶段 5 (集成) | 未开始 | |

**项目目录结构已创建：**
- `/Volumes/Projects/y_pipeline_projects` — 3 Shows, 7 Seqs, 37 Shots, 每个镜头有 .nk 模板
- `/Volumes/Projects/y_pipeline_publish` — 37 个镜头发布目录（空）
- Pipeline Hatch 已注册 CyberPunk/DragonLand/SpaceOdyssey（YAML + PostgreSQL）

---

## 下一步行动

1. **当前 ([2026-06-27])**: 集中式样式系统完成 ✅ — Color/FontSize/Styles 三件套
2. **下次**: 实现 Houdini 插件 (菜单注册、场景信息、资产导入)
3. **后续**: 实现 Maya 插件
4. **然后**: 进入数据库层 (阶段 1)

**关键决策点**:
- [x] 确认 PostgreSQL 服务器配置
- [x] 确认支持的 DCC 版本范围
- [x] 确认启动器 + 环境变量架构 ✓
- [x] 确认按需启动 UI 机制 ✓
- [x] 确认插件接入顺序: Nuke → Houdini → Maya ✓
- [ ] 确认菜单项结构

### 启动器集成接口

```python
# 启动器需要设置的环境变量
LAUNCHER_ENV = {
    "PROJECT_ROOT": "/jobs/vfx001",
    "PUBLISH_ROOT": "/jobs/vfx001/publish",
    "SHOW": "projectA",
    "SEQ": "seq001",
    "SHOT": "shot001",
}

# 可选：DCC 类型明确指定
AM_DCC_TYPE = "houdini"  # 当需要强制使用某 DCC 时
```

### 插件接口扩展

```python
class DCCPluginInterface(ABC):
    # ... 现有方法 ...

    @abstractmethod
    def register_menu(self) -> None:
        """在 DCC 中注册 Asset Manager 菜单项"""
        pass

    @abstractmethod
    def launch_ui(self, context: VFXContext) -> None:
        """启动资产管理器 UI (延迟加载)"""
        pass
```
