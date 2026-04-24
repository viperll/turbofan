# 航空发动机 Agent

这是一个面向航空发动机资料问答的本地 Agent。它的目标不是泛化聊天，而是把用户的简短输入整理成工程问题，再结合本地 PDF 手册给出带证据约束的回答。

当前项目已经覆盖四条主链路：

1. 用户短问题补全
2. PDF + OCR 本地建库
3. 上下文协议与提示词工程
4. CLI + Web 两种交互入口

默认资料目录是相邻路径 `../shujuku`，索引写入 `data/index`。

## 功能概览

- 自动识别用户问题的子系统、意图、生命周期阶段和输出要求
- 将扫描版 PDF 通过 OCR 转成可检索文本
- 基于本地 BM25 + 册别/子系统元数据加权进行检索
- 过滤跨册清单、目录页、署名页等低价值页面
- 生成 `ContextEnvelope`，把补全问题、证据、回答约束统一打包
- 未配置 LLM 时输出离线提示词预览
- 配置 OpenAI 兼容接口后可直接生成回答
- 提供本地 Web 界面查看补全问题、回答、证据和索引任务状态
- Web 端支持最近问答历史、本地导出、证据来源筛选和快捷恢复会话
- 问题补全会输出更细的任务画像：关键输入、分析维度、验证计划、待确认项和追问建议
- 回答区支持 Markdown 与公式友好显示，TeX/LaTeX 公式会优先规整成 plain-text 工程记法

## 当前项目结构

```text
main.py
agent_config.json
requirements.txt
aviation_engine_agent/
  agent.py
  config.py
  corpus.py
  models.py
  openai_compat.py
  pdf_indexer.py
  prompting.py
  protocol.py
  question_expander.py
  retriever.py
  text_utils.py
  webapp.py
  static/
  templates/
tests/
```

## 安装

```bash
python -m pip install -r requirements.txt
```

## CLI 用法

查看配置：

```bash
python main.py inspect-config
```

构建索引：

```bash
python main.py build-index --pdf-limit 2 --max-pages-per-pdf 8
```

按册别构建索引：

```bash
python main.py build-index --force --max-pages-per-pdf 32 ^
  --pdf-name "航空发动机设计手册 第8册 压气机.pdf" ^
  --pdf-name "航空发动机设计手册 第10册 涡轮.pdf"
```

查看更多子系统册别：

```bash
python main.py build-index --force --max-pages-per-pdf 24 ^
  --pdf-name "航空发动机设计手册 第12册 传动及润滑系统.pdf" ^
  --pdf-name "航空发动机设计手册 第16册 空气系统及传热分析.pdf" ^
  --pdf-name "航空发动机设计手册 第19册 转子动力学及整机振动.pdf"
```

只看问题补全：

```bash
python main.py expand "压气机喘振怎么分析"
```

执行一次问答：

```bash
python main.py ask "燃油系统故障怎么排查"
```

进入交互式模式：

```bash
python main.py chat
```

## Web 用法

启动本地 Web 界面：

```bash
python main.py web --host 127.0.0.1 --port 8000
```

如果目标端口已被占用，CLI 入口现在也会自动切换到下一个空闲端口，并打印实际访问地址。

也可以直接使用本地启动脚本：

```powershell
.\start_qwen_web.ps1
```

如果不想交互输入 API Key，也可以直接传参：

```powershell
.\start_qwen_web.ps1 -ApiKey "sk-..."
```

或者直接双击：

```text
start_qwen_web.bat
```

启动脚本会优先复用当前环境里的 `DASHSCOPE_API_KEY` / `OPENAI_API_KEY`。
如果没有找到可用 key，会提示输入。
如果 `8000` 已被占用，脚本会自动切换到下一个空闲端口并打印访问地址。

然后在浏览器打开：

```text
http://127.0.0.1:8000
```

当前 Web 界面包含三块：

- 问题工作台：输入问题、管理对话摘要、查看最近问答、恢复历史记录
- Agent 输出区：查看补全问题、回答、证据、上下文协议 JSON
- 索引控制台：选择 PDF、发起后台索引任务、查看任务状态

Web 端额外支持：

- 最近问答持久化到浏览器本地存储
- 导出当前结果为 `JSON` 或 `Markdown`
- 导出整个最近问答历史
- 按来源和关键词过滤证据
- 一键填入常见示例问题

## LLM 配置

项目当前默认已经切到 DashScope 的 OpenAI 兼容模式：

- `base_url`: `https://dashscope.aliyuncs.com/compatible-mode/v1`
- `model`: `qwen-plus`

可以通过以下环境变量覆盖：

- `DASHSCOPE_API_KEY`
- `DASHSCOPE_BASE_URL`
- `DASHSCOPE_MODEL`
- `OPENAI_BASE_URL`
- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `OPENAI_TEMPERATURE`
- `OPENAI_TIMEOUT_SECONDS`

推荐直接这样配置 Qwen：

```powershell
$env:DASHSCOPE_API_KEY="your-key"
$env:DASHSCOPE_MODEL="qwen-plus"
python main.py ask "涡轮叶片冷却设计需要考虑哪些约束"
```

如果你更习惯 OpenAI 兼容变量名，也可以这样写：

```powershell
$env:OPENAI_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
$env:OPENAI_API_KEY="your-key"
$env:OPENAI_MODEL="qwen-plus"
python main.py web
```

如果没有配置可用的 API Key，系统会返回“补全问题 + 检索证据 + 提示词预览”。

## 上下文协议

每次提问都会被整理成一个 `ContextEnvelope`，核心字段包括：

- `user_input`
- `normalized_question`
- `retrieved_evidence`
- `response_contract`
- `safety_rules`

这层协议的目的，是稳定提示词输入，而不是把用户原话直接丢给模型。

## 检索策略

当前检索不是纯文本匹配，还加入了几层工程化约束：

- 依据用户问题识别目标子系统，例如压气机、涡轮、空气系统、转子动力学、传动润滑
- 根据册别和子系统做排序加权，例如压气机问题优先提升第 8 册
- 对前言、目录、跨册清单、署名页做过滤或降权
- 增量索引时合并 `manifest`，避免新任务覆盖旧任务
- 读取索引时优先按 `manifest` 加载，避免历史残留切片污染当前检索
- 对同页多切片做去重，减少结果列表重复占坑

## 已覆盖的资料范围

当前项目已经完成 1 到 19 册全覆盖索引，当前 manifest 统计为：

- 19 册 PDF
- 234 页已处理内容
- 365 个可检索切片

其中部分关键册别已经做了更深一层的正文页索引，例如：

- 第8册 压气机
- 第9册 主燃烧室
- 第10册 涡轮
- 第12册 传动及润滑系统
- 第15册 控制及燃油系统
- 第16册 空气系统及传热分析
- 第19册 转子动力学及整机振动

如果后续要继续提升回答质量，优先建议把高频子系统册别继续往 24 到 48 页甚至更深位置扩展，而不是平均地重跑所有册别。

## 测试

运行单元测试：

```bash
python -m unittest discover -s tests -v
```

## 注意事项

- 《航空发动机设计手册》多数是扫描版 PDF，建库时会自动走 OCR
- 全量 OCR 19 册会比较耗时，建议先按子系统分批构建
- Windows 控制台默认编码可能不是 UTF-8，CLI 输出已做兼容处理
- 如果你希望检索更深入的正文内容，不要只建前 10 到 12 页，建议对目标册别至少建 24 到 32 页

## 新增的系统化能力

当前版本已经不再是“只查本地几本 PDF”的单一 RAG，而是四层协同：

1. 本地手册证据：仍然优先使用本地 PDF/OCR 索引。
2. 会话记忆：每次问答会写入 `data/memory`，后续追问会自动召回相关历史结论、约束和待确认项。
3. 扩展参考库：把 `txt / md / json / jsonl` 资料放进 `data/reference_library`，系统会自动切块并参与检索。
4. 外部文献接口：默认提供 `OpenAlex + Crossref` 的远程检索适配层，用于补充论文、方法和外部资料线索。

注意：
- 来源优先级是 `本地手册 > 扩展参考库/外部文献 > 会话记忆 > 工程经验`
- 会话记忆只用于保持连续上下文，不会覆盖型号手册
- 外部文献用于补充方法、标准、验证路线和工程背景，不直接替代型号特定定义
- 工程经验可以参与推理，但会在 Prompt Protocol 中被要求显式标注为 `Engineering inference`

## 新目录

新增模块如下：

```text
aviation_engine_agent/
  memory.py
  references.py
data/
  memory/
  reference_library/
```

## 新的 Web/CLI 控制项

Web 端新增：
- 会话 ID
- 启用记忆
- 外部参考
- 工程经验

CLI 端新增：

```bash
python main.py ask "压气机喘振怎么分析" --conversation-id conv-001
python main.py ask "燃油系统故障怎么排查" --no-memory
python main.py ask "叶片强度校核怎么做" --local-only
python main.py ask "转子动力学怎么分析" --no-priors
```

## 扩展参考库用法

把额外资料放到 `data/reference_library`，支持：

- `.txt`
- `.md`
- `.json`
- `.jsonl`

其中 `json/jsonl` 推荐字段：

```json
{
  "title": "Gas Turbine Compressor Stability Review",
  "text": "文献正文或摘要",
  "url": "https://example.com/paper",
  "topic": "compressor stability"
}
```

这样系统就可以在本地手册之外，把你自己收集的标准、论文摘要、设计规范、经验文档一起纳入检索。
