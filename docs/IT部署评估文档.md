# ESG 碳排放数据提取工具 — IT 部署评估文档

## 1. 功能概述

本工具用于 **自动从 ESG（环境、社会及治理）报告 PDF 文档中提取碳排放关键数据**，提供 Web 界面供银行内部分析师使用。

### 核心功能
- 用户通过浏览器上传 ESG 报告 PDF
- 系统自动识别并提取以下碳排放数据：
  - **范围一排放（Scope 1）**：直接温室气体排放
  - **范围二排放（Scope 2）**：间接排放（市场基准和位置基准）
  - **范围三排放（Scope 3）**：其他间接排放（如有）
  - **碳减排数据**：减排量或减排目标描述
  - **排放强度指标**：如 g CO₂/吨公里等
- 提取结果以卡片形式展示，每项数据旁附 **PDF 原文来源页面的高清截图**
- 支持中文、英文及中英双语 ESG 报告

---

## 2. 技术架构

```
┌──────────────┐     ┌─────────────────┐     ┌────────────────┐
│  浏览器      │ ←→  │  Streamlit Web  │ ←→  │  提取引擎       │
│  (用户端)    │     │  服务 (Python)  │     │  (Python)       │
└──────────────┘     └─────────────────┘     └────────────────┘
                                                    │
                          ┌─────────────────────────┤
                          │                         │
                    ┌─────▼─────┐           ┌──────▼──────┐
                    │  LLM 服务  │           │  PDF 渲染    │
                    │  (方案A/B) │           │  (本地)      │
                    └───────────┘           └─────────────┘
```

### 技术栈

| 组件 | 技术 | 说明 |
|------|------|------|
| Web 框架 | Streamlit 1.28+ | Python Web 框架，无需前端开发 |
| PDF 文本提取 | pdfplumber 0.10+ | 本地提取 PDF 文字层 |
| PDF 页面渲染 | PyMuPDF 1.24+ | 将 PDF 页面转为 PNG 图片 |
| AI 提取引擎 | 见方案 A / 方案 B | 从文本中结构化提取碳排放数据 |
| 开发语言 | Python 3.10+ | 全部代码使用 Python |

### 数据流向与安全边界

```
用户上传 PDF → [服务器临时内存] → pdfplumber 提取文本 → 关键词筛选候选页
                                                    ↓
                                         仅候选页文字 → LLM 提取
                                                    ↓
                                         返回结构化数字 → 渲染来源页 → 展示
```

- **PDF 原始文件仅存在于服务器内存中**，处理完毕后不落盘
- **发送到 LLM 的仅为碳排放相关页面的文字内容**（经关键词过滤），非整份 PDF
- **不传输 PDF 中的图表、图片、财务数据等非碳排放相关内容**

---

## 3. 部署方案

### 方案 A：云 API 接入（推荐）

使用 DeepSeek API 进行碳排放数据提取。在银行防火墙上申请白名单放行 `api.deepseek.com`（HTTPS 443 端口）。

**架构：**
```
银行内网服务器 → [防火墙白名单: api.deepseek.com:443] → DeepSeek API
```

**优点：**
- 部署简单，无需 GPU 硬件
- 提取准确率高（DeepSeek 模型对中文 ESG 报告支持良好）
- 服务器配置要求低（2 核 CPU、4 GB 内存即可）
- 每次提取成本极低（约 ¥0.02-0.07）

**配置要求：**
- Python 3.10+
- HTTPS 出站访问 `api.deepseek.com`（端口 443）
- DeepSeek API Key（需注册获取）

**依赖清单：**
```
streamlit>=1.28.0
pdfplumber>=0.10.0
PyMuPDF>=1.24.0
openai>=1.30.0
python-dotenv>=1.0.0
Pillow>=10.0.0
```

---

### 方案 B：本地 LLM 部署（完全离线）

如银行不允许任何外部 API 访问，可部署本地开源大语言模型。

**架构：**
```
银行内网服务器 + GPU服务器 → 本地 LLM 推理服务 (兼容 OpenAI API)
```

**推荐模型：**
| 模型 | 参数量 | 最低 GPU 显存 | 推荐用途 |
|------|--------|-------------|----------|
| Qwen2.5-7B-Instruct | 7B | 16 GB | 轻量部署 |
| Qwen2.5-14B-Instruct | 14B | 32 GB | 推荐方案 |
| Qwen2.5-32B-Instruct | 32B | 64 GB+ | 高精度需求 |

**推理服务框架（选其一）：**
- **vLLM**（推荐）— 高性能推理引擎，兼容 OpenAI API 格式
- **Ollama** — 最简单部署方式，一行命令启动
- **LocalAI** — 支持多种模型格式

**优点：**
- 完全离线，数据不离开银行内网
- 无 API 调用费用

**缺点：**
- 需要 GPU 服务器（可选 CPU 推理但速度较慢）
- 提取精度取决于选择的模型大小
- 需要 IT 团队维护 LLM 服务

**配置要求：**
- Web 服务器：2 核 CPU、4 GB 内存
- LLM 服务器（可同一台）：4 核+ CPU，16 GB+ 内存（CPU 推理）或 NVIDIA GPU 16 GB+ 显存
- 如使用 Ollama + Qwen2.5-7B，普通台式机即可运行

**Ollama 部署示例（2 条命令完成）：**
```bash
# 1. 安装并启动 Ollama
curl -fsSL https://ollama.com/install.sh | sh

# 2. 拉取模型
ollama pull qwen2.5:7b
```

**依赖清单（与方案 A 相同，无需 openai 包）：**
```
streamlit>=1.28.0
pdfplumber>=0.10.0
PyMuPDF>=1.24.0
python-dotenv>=1.0.0
Pillow>=10.0.0
```

**环境变量配置（指向本地 LLM）：**
```env
DEEPSEEK_API_KEY=ollama
DEEPSEEK_BASE_URL=http://localhost:11434/v1
DEEPSEEK_MODEL=qwen2.5:7b
```

---

## 4. 项目文件清单

| 文件 | 用途 | 大小 |
|------|------|------|
| `app.py` | Streamlit Web 界面入口 | ~4 KB |
| `extraction/engine.py` | 提取引擎（文本提取→关键词过滤→LLM提取→页面渲染） | ~3 KB |
| `extraction/llm_client.py` | LLM API 封装（兼容 OpenAI API 格式） | ~4 KB |
| `utils/pdf_renderer.py` | PDF 页面转图片渲染 | ~1 KB |
| `requirements.txt` | Python 依赖 | ~100 B |
| `.env` | API Key 和服务配置 | ~200 B |

> 所有代码均为 Python，总计约 250 行，不含任何第三方二进制文件。

---

## 5. 部署步骤

### 5.1 基础环境（方案 A 和 B 通用）

```bash
# 1. 确保 Python 3.10+ 已安装
python3 --version

# 2. 创建虚拟环境（推荐）
python3 -m venv venv
source venv/bin/activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量（方案 A 需填写 API Key）
cp .env.example .env
vim .env
```

### 5.2 配置示例

**方案 A（DeepSeek API）：**
```env
DEEPSEEK_API_KEY=sk-your-api-key-here
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_MODEL=deepseek-chat
```

**方案 B（本地 Ollama）：**
```env
DEEPSEEK_API_KEY=ollama
DEEPSEEK_BASE_URL=http://localhost:11434/v1
DEEPSEEK_MODEL=qwen2.5:7b
```

### 5.3 启动服务

```bash
streamlit run app.py --server.port=8000 --server.headless=true
```

访问 `http://服务器IP:8000` 即可使用。

### 5.4 生产环境建议

- 使用 `systemd` 或 `supervisor` 管理进程，确保服务异常退出后自动重启
- 前置 Nginx 反向代理，添加 HTTPS 和基础认证
- 如多人使用，设置 `streamlit run --server.maxUploadSize=200`

---

## 6. 安全评估

| 安全维度 | 评估 |
|----------|------|
| 数据外传 | 方案 A 仅传候选页文本到 DeepSeek API（约 5-15 页文字，非整份 PDF）。方案 B 无任何外传 |
| 文件存储 | PDF 在服务器内存中处理，处理完毕即释放，不写入磁盘 |
| 访问控制 | 可前置 Nginx basic auth 或 SSO 认证 |
| 输入验证 | 仅接受 `.pdf` 扩展名文件 |
| API Key | 存储在 `.env` 文件中，已通过 `.gitignore` 排除出版本控制 |
| 代码审计 | 全部代码约 250 行 Python，可完整审计 |

### 网络端口需求

| 端口 | 方向 | 用途 | 方案 |
|------|------|------|------|
| 8000 | 入站（用户→服务器） | Streamlit Web 服务 | A/B |
| 443 | 出站（服务器→外网） | DeepSeek API | 仅 A |
| 11434 | 本机回环 | 本地 LLM 推理服务 | 仅 B |

---

## 7. IT 评估检查清单

- [ ] Python 3.10+ 是否可用（或批准安装）？
- [ ] **方案 A**：是否可申请防火墙白名单放行 `api.deepseek.com:443`？
- [ ] **方案 B**：是否有可用的 GPU 服务器？如无 GPU，是否有 16 GB+ 内存的服务器用于 CPU 推理？
- [ ] 目标服务器操作系统（Linux / Windows / macOS）？
- [ ] 是否需要集成银行 SSO 统一认证？
- [ ] PDF 文件大小上限是否需要调整（当前默认 200 MB）？
- [ ] 是否需要审计日志记录每次提取操作？

---

## 8. 联系方式

如有技术问题，可联系开发团队获取进一步支持。
