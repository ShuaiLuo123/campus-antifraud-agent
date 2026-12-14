# B 方案：云服务器 + Docker 部署

> 目标：把“校园反诈哨兵”部署到一台有公网 IP 的服务器上，让评委直接打开链接就能用。  
> 下面命令以 Ubuntu 22.04/24.04 为例，服务器 IP 用 `YOUR_SERVER_IP` 代替，域名用 `your-domain.com` 代替。

## 0. 你需要准备

- 一台云服务器：阿里云/腾讯云/华为云等，2 核 2G 起，Ubuntu 22.04 或 24.04，带公网 IP。
- 服务器安全组放行：`22`（SSH）、`5000`（先用 IP:5000 测试）；如果配 Nginx，再放行 `80`、`443`。
- 一个 API Key（可选）：不填也能用演示模式；填了才是真实大模型回答。
- 本地有 PowerShell（Windows）或终端（macOS/Linux）。

> 国内服务器 + 域名 + 80/443 通常涉及备案；如果只是比赛演示，可以先用 `http://公网IP:5000`，或者用学校服务器/已备案域名。以云服务商和学校要求为准。

## 1. 上传代码（推荐传 zip，不传 .venv）

在你自己的 Windows PowerShell 里执行：

```powershell
scp "C:\Users\ShuaiLuo\Desktop\比赛\campus-antifraud-agent.zip" root@YOUR_SERVER_IP:/opt/
```

然后登录服务器：

```powershell
ssh root@YOUR_SERVER_IP
```

在服务器上解压：

```bash
cd /opt
apt update
apt install -y unzip
unzip campus-antifraud-agent.zip
cd campus-antifraud-agent
```

> 不要上传本地 `.venv`，它是 Windows 的，服务器用不了。zip 里已经排除了 `.venv`。

## 2. 配置 .env

```bash
cd /opt/campus-antifraud-agent
cp .env.example .env
nano .env
```

最少改这几项：

```dotenv
MOCK_MODE=auto
LLM_API_KEY=你的Key
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
HOST=0.0.0.0
PORT=5000
```

如果暂时没有 Key，改成：

```dotenv
MOCK_MODE=1
LLM_API_KEY=
```

这样也能启动，页面会显示“演示模式”，回答以知识库片段为主。

保存：`Ctrl+O`，回车，`Ctrl+X`。

## 3. 安装 Docker

```bash
curl -fsSL https://get.docker.com | sh
systemctl enable --now docker
docker --version
docker compose version
```

如果拉取镜像很慢，可以在云厂商“容器镜像服务”控制台获取专属加速地址，写入 `/etc/docker/daemon.json`，然后：

```bash
systemctl restart docker
```

## 4. 启动（最快方式：IP:5000）

```bash
cd /opt/campus-antifraud-agent
docker compose up -d --build
docker compose ps
docker compose logs -f
```

看到容器 `running` 后，按 `Ctrl+C` 退出日志（不会停止容器）。

在服务器本机测试：

```bash
curl http://127.0.0.1:5000/api/health
```

应该返回类似：

```json
{"status":"ok","mode":"mock","knowledge_chunks":51}
```

然后从你自己的电脑/手机 4G 打开：

```text
http://YOUR_SERVER_IP:5000
```

能打开首页、能对话、能生成报告、能玩陪练，就说明部署成功。

> 如果打不开：检查云服务器安全组是否放行 5000，服务器防火墙是否放行 5000，容器是否 running。

## 5. 更正式：Nginx + 80/443

如果不想在链接里带 `:5000`，或者想用域名/HTTPS，加 Nginx。

### 5.1 安装 Nginx

```bash
apt install -y nginx
systemctl enable --now nginx
```

### 5.2 让容器只监听本机

编辑 `docker-compose.yml`，把：

```yaml
ports:
  - "5000:5000"
```

改成：

```yaml
ports:
  - "127.0.0.1:5000:5000"
```

然后：

```bash
docker compose up -d
```

这样外网只能通过 Nginx 访问，不能直连 5000。

### 5.3 配置反向代理

```bash
nano /etc/nginx/sites-available/antifraud
```

写入（没有域名就把 `server_name` 改成 `_`）：

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }
}
```

启用并检查：

```bash
ln -s /etc/nginx/sites-available/antifraud /etc/nginx/sites-enabled/antifraud
nginx -t
systemctl reload nginx
```

现在访问：

```text
http://your-domain.com
```

没有域名就访问 `http://YOUR_SERVER_IP`（80 端口需要安全组放行）。

### 5.4 HTTPS（有域名再做）

```bash
apt install -y certbot python3-certbot-nginx
certbot --nginx -d your-domain.com
```

按提示操作，成功后访问 `https://your-domain.com`。

### 5.5 加一点限流（可选，保护 API Key）

在 Nginx 配置的 `server` 外面加：

```nginx
limit_req_zone $binary_remote_addr zone=antifraud:10m rate=20r/m;
```

在 `location /` 里加：

```nginx
limit_req zone=antifraud burst=20 nodelay;
```

然后 `nginx -t && systemctl reload nginx`。

## 6. 安全组 / 防火墙

云服务器控制台安全组入方向放行：

- `22`（SSH，最好限制来源 IP）
- `80`、`443`（Nginx）
- `5000`（只在用 `IP:5000` 测试时临时放行；配好 Nginx 后建议关闭）

Ubuntu 本机防火墙（如果启用了 ufw）：

```bash
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw enable
```

## 7. 部署后验证清单

- [ ] 服务器本机 `curl http://127.0.0.1:5000/api/health` 返回 `ok`
- [ ] 自己电脑浏览器能打开公网链接
- [ ] 手机 4G 能打开公网链接（不要只连同一个 Wi-Fi）
- [ ] 首页三个标签都能点：对话问答、可疑信息鉴定、反诈陪练
- [ ] 对话能回答并显示来源
- [ ] 鉴定报告能生成、复制、打印/保存 PDF
- [ ] 陪练能开始、3 轮后能复盘
- [ ] `docker compose logs` 没有持续报错
- [ ] 链接和二维码已经放进 PPT/视频/汇总表

## 8. 更新版本

```bash
cd /opt/campus-antifraud-agent
docker compose down
# 上传新的 zip，解压覆盖（保留 .env！）
unzip -o /opt/campus-antifraud-agent.zip -d /opt
docker compose up -d --build
```

> 覆盖前先备份 `.env`：`cp .env .env.bak`。不要把 `.env` 覆盖掉。

## 9. 常见问题

**打不开 `http://IP:5000`**
- 云安全组没放行 5000
- 服务器 ufw 没放行
- 容器没 running：`docker compose ps`
- 端口被占用：`docker compose logs`

**Nginx 502**
- 容器没启动
- `proxy_pass` 端口不对
- 容器只监听 127.0.0.1 但 Nginx 在另一台机器（本方案 Nginx 和容器在同一台，没问题）

**页面能开，但回答报错**
- `.env` 的 Key/Base URL/模型名不对
- 没有余额/额度
- 服务器访问不了模型 API
- 先改 `MOCK_MODE=1` 验证页面，再排查模型

**Docker 拉镜像慢**
- 配置云厂商的镜像加速器
- 或者用云厂商的容器镜像服务

**磁盘满了**
```bash
docker system prune -af
```

**中文乱码**
- 本项目页面/文件都是 UTF-8；Docker 镜像默认支持。如果终端乱码，是终端编码问题，不是页面问题。

## 10. 比赛提交注意

- 主入口是**公网链接/二维码**，不是 zip。
- zip 可以作为“源代码附件”一起交。
- 作品提交后要保持公开可见，服务器至少开到 2027 年 5 月。
- 如果链接带 `:5000`，也能用，但正式一点建议 Nginx + 域名/HTTPS。
- 不要把 `.env`、API Key、服务器密码发到群里或写进 PPT。
- 服务器到期/欠费会导致链接打不开，提前设置续费提醒。

## 11. 你需要提供给评委/学校的

- 公网链接
- 二维码（由链接生成）
- 测试账号（本项目不需要登录，可写“无需账号”）
- 3—5 分钟演示视频（防现场网络/服务器故障）
- 一页纸说明：作品是什么、怎么用、测试数据

## 12. 最小命令速查

```bash
# 上传 zip 后
cd /opt
unzip campus-antifraud-agent.zip
cd campus-antifraud-agent
cp .env.example .env
nano .env

# 安装 Docker
curl -fsSL https://get.docker.com | sh
systemctl enable --now docker

# 启动
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:5000/api/health
```

然后浏览器打开 `http://YOUR_SERVER_IP:5000`。
