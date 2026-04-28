# CodingPlan Usage Monitor

Windows 系统托盘应用，实时监控多个 Coding Plan 平台（大模型 API）的 token 消耗和请求数。

由于百度千帆、火山方舟、京东云等平台没有公开的用量/配额查询 API，本应用通过**本地 HTTP 代理拦截**的方式，自动记录每次 API 调用的 token 消耗。

---

## 功能特性

- **多平台支持**：火山方舟（已实现）、百度千帆、京东云、opencode go（预留接口）
- **本地代理拦截**：自动记录 API 请求中的 token 消耗，无需平台提供用量接口
- **按模型统计**：每个平台内按不同模型分别展示用量
- **平台总限额**：支持 Token 限额 + 请求数限额，可分别启用
- **三种重置周期**：5小时重置 / 周重置 / 月重置
- **配额预警**：绿/橙/红三色进度条（<70% 绿 / 70-89% 橙 / >=90% 红）
- **手动补录**：支持手动输入当前累计用量进行校准
- **系统托盘**：常驻任务栏，点击展开用量面板
- **数据持久化**：SQLite 本地存储，支持导出 CSV
- **API Key 加密**：Windows DPAPI 保护，导出时脱敏

---

## 安装

### 环境要求

- Windows 10/11
- Python 3.11+

### 安装依赖

```bash
cd coding-plan-usage-monitor
pip install -r requirements.txt
```

---

## 使用

### 1. 启动应用

```bash
python main.py
```

系统托盘会出现一个图标，点击可展开用量面板。

### 2. 添加平台

1. 右键托盘图标 → **设置**
2. 切换到 **平台管理** Tab
3. 点击 **+ 添加**
4. 填写：
   - **名称**：自定义，如"火山方舟-主账号"
   - **类型**：选择 `volcengine` / `qianfan` / `jdcloud` / `codebuddy`
   - **Base URL**：平台的 API 地址
     - 火山方舟示例：`https://ark.cn-beijing.volces.com/api/coding/v3`
   - **API Key**：你的 Coding Plan API Key
   - **限额**：启用 Token 限额和/或请求数限额，填写数值
   - **重置周期**：选择 `5hour` / `weekly` / `monthly`
5. 点击 **保存**

### 3. 启动代理

1. 切换到 **代理设置** Tab
2. 点击 **启动代理**
3. 复制对应平台的 **代理 URL 模板**

### 4. 配置 IDE

在 OpenCode / CodeBuddy 的 API 设置中：

- **保持 API Key 不变**
- **将 Base URL 替换为代理 URL**

例如：

| 设置项 | 原值 | 新值 |
|:---|:---|:---|
| Base URL | `https://ark.cn-beijing.volces.com/api/coding/v3` | `http://127.0.0.1:18080/volcengine/api/coding/v3` |
| API Key | `ark-xxxx` | 保持不变 |

### 5. 正常使用

每次通过 IDE 发起 API 调用时：

1. 请求自动经过本地代理
2. 代理解析响应中的 `usage` 字段
3. Token 消耗和请求数实时记录到数据库
4. 系统托盘图标状态自动更新

### 6. 查看用量

- **点击托盘图标**：展开用量面板，查看各平台/模型用量
- **展开平台卡片**：查看按模型明细、限额进度条

### 7. 手动校准

如果从其他设备/渠道也调用了 API，本地计数会不准确：

1. 打开设置 → **手动补录** Tab
2. 选择平台和模型
3. 输入当前累计 tokens / 请求数（正数增加，负数减少）
4. 点击 **应用校准**

---

## 项目结构

```
coding-plan-usage-monitor/
├── main.py                  # 程序入口
├── app.py                   # 应用生命周期整合
├── requirements.txt         # Python 依赖
│
├── proxy/                   # HTTP 代理层
│   ├── server.py            # aiohttp 代理服务
│   ├── interceptor.py       # 请求/响应拦截
│   └── platforms/           # 平台解析器
│       ├── base.py          # 抽象基类
│       ├── volcengine.py    # 火山方舟
│       ├── qianfan.py       # 百度千帆（预留）
│       └── jdcloud.py       # 京东云（预留）
│
├── core/                    # 数据与业务逻辑
│   ├── database.py          # SQLite 数据层
│   ├── config_store.py      # 配置管理 + DPAPI 加密
│   └── usage_tracker.py     # 用量聚合 + 限额计算
│
└── ui/                      # 界面层
    ├── tray_icon.py         # 系统托盘
    ├── main_panel.py        # 弹出主面板
    ├── platform_card.py     # 平台折叠卡片
    └── settings_dialog.py   # 设置面板
```

---

## 注意事项

1. **代理仅监听 localhost** (`127.0.0.1`)，不会暴露给局域网，API Key 安全由 Windows DPAPI 加密保护。
2. **Stream 模式**：部分流式响应可能不含 `usage` 字段，此时只记录请求数，token 记为 0。
3. **多设备调用**：代理只能拦截本机请求，其他设备的调用需通过手动补录校准。
4. **端口冲突**：代理默认使用 18080 端口，如被占用会自动尝试 18081、18082 等。

---

## 后续扩展

- [ ] 百度千帆 / 京东云 / opencode go 解析器（用户提供 Base URL 和响应格式后可快速接入）
- [ ] 用量趋势图表（7日/30日折线图）
- [ ] Windows 开机自启
- [ ] 企业微信/钉钉/飞书通知
- [ ] 多语言支持（中文/英文）

---

## License

MIT
