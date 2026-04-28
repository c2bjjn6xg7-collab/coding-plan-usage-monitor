# CodingPlan Usage Monitor - 实现计划

> 状态：已确认 | 版本：v1.0 | 日期：2026-04-23

---

## 1. 项目概述

**CodingPlan Usage Monitor** 是一个 Windows 原生系统托盘应用，用于实时监控多个 Coding Plan 平台（大模型 API）的 token 消耗和请求数。

由于百度千帆、火山方舟、京东云等平台**没有公开可用的用量/配额查询 API**，本方案采用**本地 HTTP 代理拦截**的方式，自动记录每次 API 调用的 token 消耗，实现用量统计和配额预警。

---

## 2. 需求确认

### 2.1 支持平台

| 平台 | 状态 | 说明 |
|:---|:---|:---|
| 火山方舟（Volcengine Ark） | **优先实现** | 已通过 API 测试验证响应体含 `usage` 字段 |
| 百度千帆（Qianfan） | 预留接口 | 用户后续提供 Base URL 和响应格式后补充 |
| 京东云（JD Cloud） | 预留接口 | 用户后续提供 Base URL 和响应格式后补充 |
| CodeBuddy | 预留接口 | 用户后续提供 Base URL 和响应格式后补充 |

### 2.2 核心功能

- [x] **多平台管理**：支持添加/编辑/删除多个 Coding Plan 平台
- [x] **本地代理拦截**：通过 localhost HTTP 代理自动记录 API 调用
- [x] **Token 计数**：自动提取每次调用的 input/output/total tokens
- [x] **请求数计数**：自动记录每次 API 请求
- [x] **按模型统计**：每个平台内按不同模型分别展示用量
- [x] **平台总限额**：每个平台配置总 token 限额和/或总请求数限额
- [x] **配额预警**：绿/橙/红三色进度条预警（<70% 绿 / 70-89% 橙 / >=90% 红）
- [x] **多种重置周期**：5小时重置 / 周重置 / 月重置
- [x] **手动补录**：支持手动输入当前累计用量进行校准
- [x] **系统托盘**：常驻任务栏，点击展开用量面板
- [x] **数据持久化**：SQLite 本地存储，支持导出 CSV

### 2.3 技术栈

| 组件 | 选型 | 理由 |
|:---|:---|:---|
| GUI 框架 | PySide6 | 跨平台 Qt 绑定，支持系统托盘、无边框窗口 |
| 代理服务器 | aiohttp | 异步高性能 HTTP 代理，支持请求/响应拦截 |
| 数据存储 | SQLite | 零配置、单文件、Python 内置支持 |
| 配置加密 | Windows DPAPI + Fernet | 利用系统级加密保护 API Key |
| 打包工具 | PyInstaller | 打包为独立 exe |

---

## 3. 系统架构

### 3.1 运行时架构

```
┌──────────────────┐      HTTP       ┌──────────────────────┐      HTTPS      ┌───────────────┐
│   OpenCode /     │ ───────────────→ │  用量监控器代理        │ ──────────────→ │  火山方舟      │
│   CodeBuddy      │  localhost:18080 │  localhost:18080     │   转发请求       │  真实 API     │
│   (IDE/插件)      │                 │                      │                 │               │
└──────────────────┘                 │  • 解析请求体          │                 └───────────────┘
                                     │  • 解析响应体 usage    │
                                     │  • 记录模型名          │                 ┌───────────────┐
                                     │  • 累加 token/request │ ──────────────→ │  百度千帆      │
                                     │                      │                 │  (后续支持)   │
                                     │  • 写入 SQLite       │                 └───────────────┘
                                     │  • 更新系统托盘       │
                                     └──────────────────────┘
```

### 3.2 代理路由规则

```
POST http://localhost:18080/volcengine/api/coding/v3/chat/completions
  ↓ 转发到
POST https://ark.cn-beijing.volces.com/api/coding/v3/chat/completions

POST http://localhost:18080/qianfan/v2/chat
  ↓ 转发到 (用户配置后生效)
POST https://qianfan.baidubce.com/v2/chat
```

### 3.3 项目目录结构

```
coding-plan-usage-monitor/
├── main.py                      # 程序入口
├── app.py                       # PySide6 QApplication + 系统托盘生命周期
├── requirements.txt             # Python 依赖
│
├── proxy/
│   ├── server.py                # aiohttp 代理主服务 (localhost:18080)
│   ├── interceptor.py           # 请求/响应拦截 + usage 解析
│   └── platforms/
│       ├── base.py              # 平台解析器抽象基类
│       ├── volcengine.py        # 火山方舟解析器
│       ├── qianfan.py           # 百度千帆解析器 (预留)
│       └── jdcloud.py           # 京东云解析器 (预留)
│
├── core/
│   ├── database.py              # SQLite 数据层 (建表 + CRUD + 聚合查询)
│   ├── config_store.py          # 配置管理 + Windows DPAPI 加密
│   └── usage_tracker.py         # 用量聚合 + 限额计算 + 重置周期
│
└── ui/
    ├── tray_icon.py             # 系统托盘图标 + 右键菜单
    ├── main_panel.py            # 弹出主面板 (平台卡片列表 + Header)
    ├── platform_card.py         # 单个平台折叠卡片 (模型明细 + 进度条)
    └── settings_dialog.py       # 设置/平台管理/手动补录/数据导出
```

---

## 4. 数据模型

### 4.1 数据库 Schema

```sql
-- 平台配置表
CREATE TABLE platforms (
    id              TEXT PRIMARY KEY,           -- UUID
    name            TEXT NOT NULL,              -- 用户自定义名称
    platform_type   TEXT NOT NULL,              -- 'volcengine' | 'qianfan' | 'jdcloud' | 'codebuddy'
    base_url        TEXT NOT NULL,              -- 真实 API Base URL
    encrypted_api_key TEXT,                    -- DPAPI 加密后的 API Key
    is_enabled      INTEGER DEFAULT 1,         -- 是否启用

    -- 限额配置 (两者都配，但可选生效)
    total_token_limit       INTEGER,           -- 总 token 限额 (null = 不限制)
    total_request_limit     INTEGER,           -- 总请求数限额 (null = 不限制)
    reset_cycle             TEXT NOT NULL,     -- '5hour' | 'weekly' | 'monthly'

    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 逐条用量记录表
CREATE TABLE usage_records (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    platform_id     TEXT NOT NULL,
    model_name      TEXT,                      -- 模型名，如 'doubao-1-5-pro-32k-250115'
    endpoint        TEXT,                      -- API 端点路径
    input_tokens    INTEGER DEFAULT 0,
    output_tokens   INTEGER DEFAULT 0,
    total_tokens    INTEGER DEFAULT 0,
    request_count   INTEGER DEFAULT 1,         -- 通常为 1，stream 模式可能为 0
    timestamp       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (platform_id) REFERENCES platforms(id)
);

-- 按天聚合表 (加速查询)
CREATE TABLE daily_stats (
    platform_id     TEXT NOT NULL,
    model_name      TEXT,
    date            TEXT NOT NULL,             -- YYYY-MM-DD
    total_requests  INTEGER DEFAULT 0,
    total_input_tokens   INTEGER DEFAULT 0,
    total_output_tokens  INTEGER DEFAULT 0,
    total_tokens    INTEGER DEFAULT 0,

    PRIMARY KEY (platform_id, model_name, date)
);

-- 校准记录表 (手动补录)
CREATE TABLE calibration_records (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    platform_id     TEXT NOT NULL,
    model_name      TEXT,
    token_adjustment    INTEGER DEFAULT 0,     -- 正数 = 增加，负数 = 减少
    request_adjustment  INTEGER DEFAULT 0,
    note            TEXT,
    timestamp       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (platform_id) REFERENCES platforms(id)
);
```

### 4.2 核心数据结构

```python
# 平台配置
@dataclass
class PlatformConfig:
    id: str
    name: str
    platform_type: str          # 'volcengine' | 'qianfan' | 'jdcloud' | 'codebuddy'
    base_url: str               # 真实 API 地址
    api_key: str                # 解密后的 API Key
    is_enabled: bool = True
    total_token_limit: Optional[int] = None
    total_request_limit: Optional[int] = None
    reset_cycle: str = 'monthly'  # '5hour' | 'weekly' | 'monthly'

# 模型用量统计
@dataclass
class ModelUsage:
    model_name: str
    requests: int
    input_tokens: int
    output_tokens: int
    total_tokens: int

# 平台用量汇总
@dataclass
class PlatformUsage:
    platform_id: str
    platform_name: str
    platform_type: str
    reset_cycle: str
    cycle_start: datetime
    cycle_end: datetime
    models: List[ModelUsage]
    total_requests: int
    total_tokens: int
    token_limit: Optional[int]
    request_limit: Optional[int]
    token_usage_pct: Optional[float]    # 0-100
    request_usage_pct: Optional[float]  # 0-100
    alert_level: str                    # 'green' | 'orange' | 'red'
```

---

## 5. 限额与重置周期

### 5.1 重置周期定义

| 周期类型 | 计算方式 | 示例 |
|:---|:---|:---|
| `5hour` | 当前时间向前取整到最近的 5 小时边界 | 当前 14:30 → 周期为 10:00 ~ 15:00 |
| `weekly` | 本周一 00:00:00 至下周一 00:00:00 | 周一 00:00 ~ 下周一 00:00 |
| `monthly` | 本月 1 日 00:00:00 至下月 1 日 00:00:00 | 4月1日 00:00 ~ 5月1日 00:00 |

### 5.2 限额类型（可选）

用户添加平台时，可选择启用以下一种或两种限额：

- **Token 限额**：限制当前周期内累计消耗的 total_tokens
- **请求数限额**：限制当前周期内累计发起的 API 请求数

两者同时启用时，**预警颜色取更紧张的一方**。

### 5.3 预警颜色规则

```python
def get_alert_level(percentage: Optional[float]) -> str:
    if percentage is None:
        return 'green'
    if percentage >= 90:
        return 'red'      # #FF375F
    if percentage >= 70:
        return 'orange'   # #FF9F0A
    return 'green'        # #30D158
```

---

## 6. 代理层设计

### 6.1 代理服务器 (`proxy/server.py`)

- 基于 `aiohttp.web.Application`
- 监听 `localhost:18080`
- 自动检测端口冲突，冲突时尝试 `18081`, `18082` ...
- 路由：`/{platform_name}/**path` → 转发到对应真实 Base URL

### 6.2 拦截器 (`proxy/interceptor.py`)

拦截流程：

```
1. 收到请求
   └─→ 匹配 platform_name → 查找平台配置
   └─→ 检查 platform.is_enabled
   └─→ 构造目标 URL (base_url + path)
   └─→ 转发请求 (保留所有 Headers，替换 Host)

2. 收到响应
   └─→ 检查 Content-Type 是否为 application/json
   └─→ 解析响应体
   └─→ 调用对应 PlatformParser.extract_usage()
   └─→ 异步写入 usage_records 表
   └─→ 发送信号更新 UI

3. 返回原始响应给客户端 (不做任何修改)
```

### 6.3 平台解析器接口 (`proxy/platforms/base.py`)

```python
class PlatformParser(ABC):
    @property
    @abstractmethod
    def platform_type(self) -> str: ...

    @abstractmethod
    def match(self, path: str) -> bool:
        """判断请求路径是否属于本平台"""

    @abstractmethod
    def get_target_url(self, base_url: str, path: str) -> str:
        """将本地代理路径转换为真实 URL"""

    @abstractmethod
    def extract_model(self, request_body: dict) -> Optional[str]:
        """从请求体提取模型名"""

    @abstractmethod
    def extract_usage(self, response_body: dict) -> dict:
        """
        从响应体提取 usage 数据
        返回: {"input_tokens": int, "output_tokens": int, "total_tokens": int}
        """
```

### 6.4 火山方舟解析器 (`proxy/platforms/volcengine.py`)

已验证的请求/响应格式：

**请求：**
```json
POST /api/coding/v3/chat/completions
{
  "model": "doubao-1-5-pro-32k-250115",
  "messages": [{"role": "user", "content": "..."}]
}
```

**响应：**
```json
{
  "choices": [...],
  "usage": {
    "prompt_tokens": 12,
    "completion_tokens": 5,
    "total_tokens": 17
  }
}
```

提取逻辑：
- `model` → `request_body["model"]`
- `input_tokens` → `response_body["usage"]["prompt_tokens"]`
- `output_tokens` → `response_body["usage"]["completion_tokens"]`
- `total_tokens` → `response_body["usage"]["total_tokens"]`

---

## 7. UI 设计

### 7.1 系统托盘 (`ui/tray_icon.py`)

- `QSystemTrayIcon` 常驻任务栏右下角
- 左键单击：弹出主面板
- 右键菜单：
  - 刷新数据
  - 打开设置
  - 退出
- 图标状态：
  - 默认状态：正常图标
  - 预警状态（任一平台 >=70%）：橙色图标
  - 告警状态（任一平台 >=90%）：红色图标
  - 无数据 / 无平台：灰色图标

### 7.2 主面板 (`ui/main_panel.py`)

- 无边框 QWidget，带圆角和阴影
- 尺寸：约 `340 × 520`
- 布局：
  - **Header**：应用名 "CodingPlan Monitor" + 刷新按钮 + 设置按钮 + 关闭按钮
  - **ScrollArea**：垂直排列的平台卡片列表
  - **StatusBar**：代理状态（运行中/已停止）+ 最后更新时间

### 7.3 平台卡片 (`ui/platform_card.py`)

**收起状态：**
```
┌────────────────────────────────────┐
│ ▶  火山方舟 - 主账号     [PRO]  45% │
│     今日: 1,234 请求 | 2.5M tokens  │
│     ████████████░░░░░░░░░░░░░░░░  │
└────────────────────────────────────┘
```

**展开状态：**
```
┌────────────────────────────────────┐
│ ▼  火山方舟 - 主账号     [PRO]  45% │
│ ┌────────────────────────────────┐ │
│ │ 模型名          请求   Tokens  │ │
│ │ doubao-pro      500    1.2M    │ │
│ │ doubao-lite     734    1.3M    │ │
│ └────────────────────────────────┘ │
│ Token 限额: 2.5M / 5M (50%)        │
│ 请求限额: 1,234 / 10,000 (12%)     │
│ [手动校准]                         │
└────────────────────────────────────┘
```

### 7.4 设置面板 (`ui/settings_dialog.py`)

**Tab 1 - 平台管理：**
- 添加平台：选择类型 → 输入名称 → 输入 Base URL → 输入 API Key
- 平台列表：每个平台显示名称、类型、限额概览
- 编辑/删除平台
- 限额配置：启用 token 限额（数值输入）、启用请求数限额（数值输入）、重置周期下拉选择

**Tab 2 - 代理设置：**
- 代理端口（默认 18080，显示当前实际端口）
- 启动/停止代理按钮
- 代理 URL 模板展示框（可复制）：
  ```
  火山方舟: http://localhost:18080/volcengine
  百度千帆: http://localhost:18080/qianfan
  ```

**Tab 3 - 手动补录：**
- 选择平台下拉框
- 选择模型下拉框（或留空表示全平台）
- 输入当前累计 tokens
- 输入当前累计请求数
- 备注文本框
- 提交按钮

**Tab 4 - 数据管理：**
- 导出用量历史为 CSV
- 清空所有用量数据（保留平台配置）
- 备份配置
- 恢复配置

---

## 8. 安全设计

### 8.1 API Key 加密

- 使用 `cryptography.fernet.Fernet` 对称加密
- 密钥通过 Windows DPAPI (`ctypes.windll.crypt32.CryptProtectData`) 保护
- 加密后的 key 存储在 SQLite 中
- 导出配置时，API Key 字段脱敏显示为 `sk-****xxxx`

### 8.2 代理安全

- 代理仅监听 `127.0.0.1`（localhost），不暴露给局域网
- 转发请求时严格保留原始 Authorization Header
- 不记录请求/响应中的消息内容，仅提取 usage 数字

---

## 9. 使用流程

### 9.1 首次使用

1. 启动应用，系统托盘出现图标
2. 打开设置 → 添加平台：
   - 选择平台类型（如"火山方舟"）
   - 输入自定义名称（如"主账号"）
   - 输入真实 Base URL（如 `https://ark.cn-beijing.volces.com/api/coding/v3`）
   - 输入 API Key
   - 配置限额：启用 token 限额（如 5,000,000）、启用请求数限额（如 10,000）
   - 选择重置周期（如"月重置"）
3. 切换到"代理设置"Tab，点击"启动代理"
4. 复制对应平台的代理 URL 模板
5. 在 OpenCode / CodeBuddy 的 API 设置中，将 Base URL 替换为代理 URL
   - 原：`https://ark.cn-beijing.volces.com/api/coding/v3`
   - 新：`http://localhost:18080/volcengine/api/coding/v3`
6. 保持 API Key 不变
7. 正常使用 IDE，代理自动记录用量

### 9.2 日常使用

- 每次 API 调用自动经过代理，用量实时记录到数据库
- 系统托盘图标显示当前最紧张的平台状态
- 点击图标展开主面板，查看各平台/模型用量详情
- 限额达到 70% 时图标变橙，达到 90% 时变红

### 9.3 定期校准

- 如果从其他设备或渠道也调用了 API，用量会不准确
- 打开设置 → 手动补录，输入实际累计值进行校准
- 校准记录会写入 `calibration_records` 表，参与汇总计算

---

## 10. 实现计划（Phase 分解）

### Phase 1：数据层与配置 (预计 1 小时)

- [ ] `core/database.py` - SQLite 建表、CRUD、聚合查询
- [ ] `core/config_store.py` - 配置序列化、DPAPI 加密/解密
- [ ] `core/usage_tracker.py` - 重置周期计算、用量聚合、限额预警

### Phase 2：代理层 (预计 1.5 小时)

- [ ] `proxy/platforms/base.py` - 抽象基类
- [ ] `proxy/platforms/volcengine.py` - 火山方舟解析器
- [ ] `proxy/platforms/qianfan.py` - 百度千帆解析器（预留骨架）
- [ ] `proxy/platforms/jdcloud.py` - 京东云解析器（预留骨架）
- [ ] `proxy/interceptor.py` - 请求/响应拦截逻辑
- [ ] `proxy/server.py` - aiohttp 代理服务启动/停止

### Phase 3：UI 层 (预计 2 小时)

- [ ] `ui/tray_icon.py` - 系统托盘图标 + 菜单
- [ ] `ui/main_panel.py` - 主面板框架 + Header + ScrollArea
- [ ] `ui/platform_card.py` - 平台折叠卡片（模型明细表 + 进度条）
- [ ] `ui/settings_dialog.py` - 设置面板（4 个 Tab）

### Phase 4：应用整合 (预计 0.5 小时)

- [ ] `app.py` - QApplication 生命周期、信号连接、代理与 UI 协调
- [ ] `main.py` - 程序入口、单实例检查、异常处理
- [ ] `requirements.txt` - 依赖列表

### Phase 5：测试验证 (预计 1 小时)

- [ ] 代理转发功能测试（使用用户提供的火山方舟 Key）
- [ ] Token 提取和计数准确性测试
- [ ] 限额预警逻辑测试
- [ ] 数据持久化测试
- [ ] UI 交互测试

---

## 11. 依赖清单

```txt
# requirements.txt
PySide6>=6.6.0
aiohttp>=3.9.0
cryptography>=42.0.0
```

---

## 12. 风险与已知限制

| 风险 | 影响 | 缓解措施 |
|:---|:---|:---|
| 平台响应格式变更 | 解析失败，无法记录用量 | 解析器添加异常捕获，失败时只记录请求数不记录 token |
| Stream 模式响应 | 可能不含 usage 字段 | 记录请求数，token 记为 0，用户通过手动补录校准 |
| 代理端口冲突 | 启动失败 | 自动扫描可用端口，UI 显示实际使用端口 |
| 多设备调用 | 本地计数不准确 | 手动补录功能定期校准 |
| API Key 泄露 | 安全风险 | DPAPI 加密存储，导出时脱敏 |

---

## 13. 后续扩展（Phase 2）

- [ ] 支持更多平台（百度千帆、京东云、CodeBuddy）- 用户提供 Base URL 和响应格式后即可快速接入
- [ ] 支持 ZAI（智谱）- 复用原项目的 monitor API 直接查询
- [ ] 用量趋势图表（7 日/30 日折线图）
- [ ] Windows 开机自启
- [ ] 用量达到阈值时发送企业微信/钉钉/飞书通知
- [ ] 多语言支持（中文/英文）

---

*本计划经用户确认后生效，作为开发依据。*
