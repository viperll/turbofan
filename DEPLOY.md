# Web 页面发布说明

这个项目不是纯静态网页，而是一个 `FastAPI` Web 服务。要让别人使用，本质上是把服务部署到别人能访问的机器上，并把 PDF 数据、索引和 API Key 一起准备好。

## 方案 1：局域网共享

适合办公室、实验室或同一 Wi-Fi 下快速给别人试用。

1. 安装依赖。

```powershell
python -m pip install -r requirements.txt
```

2. 准备好资料目录和索引。

- `agent_config.json` 里的 `pdf_root` 默认指向 `../shujuku`
- 如果还没建索引，先执行：

```powershell
python main.py build-index
```

3. 配置模型接口。

```powershell
$env:DASHSCOPE_API_KEY="your-key"
```

4. 监听所有网卡，而不是只监听本机。

```powershell
python main.py web --host 0.0.0.0 --port 8000
```

5. 让别人通过你的局域网 IP 访问。

```text
http://你的电脑IP:8000
```

可以用下面命令查看本机 IP：

```powershell
ipconfig
```

注意：

- Windows 防火墙需要放行 `8000` 端口
- 你的电脑必须一直开着
- 当前版本已经支持注册 + 用户名密码登录
- 用户和会话默认保存在 `data/auth/users.json` 与 `data/auth/sessions.json`
- 如果是公网部署，建议把开放注册改成按需开启，避免任何人都能自动注册

## 方案 2：云服务器公网部署

适合让外部用户长期访问。

### 推荐架构

- 1 台 Linux 云服务器
- 1 个域名
- 1 个反向代理（`Nginx` 或 `Caddy`）
- HTTPS 证书

### 部署步骤

1. 把代码传到服务器。
2. 把 PDF 资料目录一并传上去，或提前把 `data/index` 也传上去。
3. 安装依赖并设置环境变量。
4. 用 `0.0.0.0` 启动服务。
5. 用反向代理把域名转发到 `8000` 端口。

最小启动命令：

```bash
export DASHSCOPE_API_KEY="your-key"
python main.py web --host 0.0.0.0 --port 8000
```

如果你已经提前建好索引，公网机器就不需要现场跑完整 OCR，启动会更快。

## 方案 3：Docker 部署

仓库已经补了 `Dockerfile`，可以直接容器化。

### 构建镜像

```bash
docker build -t aviation-engine-agent .
```

### 运行容器

假设服务器上目录如下：

- `/srv/engine-agent/shujuku`
- `/srv/engine-agent/data`

可以这样运行：

```bash
docker run -d \
  --name aviation-engine-agent \
  -p 8000:8000 \
  -e DASHSCOPE_API_KEY="your-key" \
  -v /srv/engine-agent/data:/app/data \
  -v /srv/engine-agent/shujuku:/app/shujuku \
  aviation-engine-agent
```

容器会默认使用仓库里新增的 `agent_config.docker.json`，其中已经把数据路径改成了容器内路径：

- `pdf_root=/app/shujuku`
- `index_dir=/app/data/index`
- `memory_dir=/app/data/memory`
- `reference_library_dir=/app/data/reference_library`

启动后访问：

```text
http://服务器IP:8000
```

## 生产环境建议

- 把 `python main.py build-index` 放在上线前执行，不要让首次访问触发大规模 OCR
- 使用 `Nginx` 或 `Caddy` 做 HTTPS 和域名转发
- 当前已经有基础账号密码登录，但它是单机文件存储，更适合单机部署
- 如果公开开放注册，等于任何人都可以创建账号；生产环境建议把 `allow_registration` 改成 `false`
- 如果要多人长期使用，建议限制并发和请求频率，避免 API Key 被滥用
- `IndexJobRegistry` 是内存态的，当前更适合单进程部署

## 最直接的落地建议

如果你现在只是想“先让别人能打开”：

1. 在你自己的电脑上执行 `python main.py web --host 0.0.0.0 --port 8000`
2. 放行 Windows 防火墙端口
3. 把 `http://你的局域网IP:8000` 发给别人

如果你想“长期稳定给外部用户用”：

1. 把项目部署到云服务器
2. 用 Docker 跑起来
3. 再用 `Nginx/Caddy + 域名 + HTTPS` 对外发布
