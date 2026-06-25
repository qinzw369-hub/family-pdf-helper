# 腾讯云生产部署说明

## 1. 推荐服务器配置

- 腾讯云 CVM Ubuntu 22.04 LTS
- 2 核 4GB 起步，建议 4 核 8GB
- 系统盘 80GB 起步
- 安全组开放 80、443、22

OnlyOffice Document Server 比普通 FastAPI 更吃内存。复杂 Word 转 PDF 较多时，优先升级内存。

## 2. 安装 Docker 和 Docker Compose

```bash
sudo apt update
sudo apt install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable docker
sudo systemctl start docker
```

## 3. 上传项目

```bash
scp -r family-pdf-helper ubuntu@你的服务器IP:/home/ubuntu/family-pdf-helper
ssh ubuntu@你的服务器IP
cd /home/ubuntu/family-pdf-helper
```

## 4. 配置环境变量

创建 `.env`：

```bash
cat > .env <<'EOF'
PUBLIC_BASE_URL=https://你的正式域名
DOCX_CONVERTER=auto
ONLYOFFICE_CONVERT_TIMEOUT=600
ONLYOFFICE_DOWNLOAD_TIMEOUT=300
ONLYOFFICE_VERIFY_PUBLIC_URL=false
EOF
```

Compose 内部会使用：

```text
ONLYOFFICE_CONVERTER_URL=http://onlyoffice
ONLYOFFICE_FILE_BASE_URL=http://api:8000
```

这意味着 OnlyOffice 拉源 Word 文件走 Docker 内网，不走公网、不走 Cloudflare。

当前 `docker-compose.yml` 中 OnlyOffice 设置了 `JWT_ENABLED=false`，便于首版部署和内网调用。风险是同一 Docker 网络内的服务可以直接访问 OnlyOffice 转换接口；生产增强版建议后续开启 JWT，并在 FastAPI 调用 OnlyOffice 时带 token。

## 5. 配置 HTTPS 证书

把正式域名证书放到：

```text
deploy/certs/fullchain.pem
deploy/certs/privkey.pem
```

可以使用腾讯云 SSL 证书、宝塔申请证书，或 certbot 生成后复制到该目录。

## 6. 启动服务

```bash
docker compose up -d --build
docker compose ps
```

检查健康接口：

```bash
curl https://你的正式域名/health
```

## 7. 配置域名

在域名 DNS 中添加 A 记录：

```text
你的正式域名 -> 腾讯云服务器公网 IP
```

## 8. 微信小程序合法域名

在微信公众平台配置：

- request 合法域名：`https://你的正式域名`
- uploadFile 合法域名：`https://你的正式域名`
- downloadFile 合法域名：`https://你的正式域名`

小程序 `miniprogram/utils/api.js` 的 `BASE_URL` 也要改成同一个 HTTPS 域名。

## 9. 查看日志

```bash
docker compose logs -f api
docker compose logs -f onlyoffice
docker compose logs -f nginx
```

Word 转 PDF 重点看 api 日志中的：

```text
converter_endpoint=http://onlyoffice/converter
input_url=http://api:8000/internal/uploads/xxx.docx
engine=onlyoffice
```

当前异步任务状态使用 FastAPI 进程内存 `job_store` 保存。服务重启后，未完成任务状态会丢失；用户需要重新上传转换。首版可以接受，后续并发量上来后建议接 Redis 或数据库。

## 10. 重启服务

```bash
docker compose restart api
docker compose restart onlyoffice
docker compose restart nginx
```

完整重建：

```bash
docker compose down
docker compose up -d --build
```

## 11. 文件定时清理

后端启动和接口调用时会清理 24 小时前文件。`docker-compose.yml` 还包含独立 `cleanup` 容器，每小时执行一次：

```bash
docker compose logs -f cleanup
```

如果不使用 Compose，也可以在宿主机添加 cron：

```bash
crontab -e
```

加入：

```text
0 * * * * cd /home/ubuntu/family-pdf-helper && docker compose exec -T api python scripts/cleanup_files.py >> /var/log/family-pdf-cleanup.log 2>&1
```

## 12. 上传限制

- 图片转 PDF 一次最多 8 张
- 单张图片最大 10MB
- Word 文件最大 30MB，仅支持 `.docx`
- 超限会返回 JSON 错误，小程序应直接展示后端错误文案

## 13. 上线前检查

- `PUBLIC_BASE_URL` 是正式 HTTPS 域名
- Nginx 证书文件存在
- 腾讯云安全组开放 80/443
- 微信后台配置 request/uploadFile/downloadFile 合法域名
- `DOCX_CONVERTER=auto`
- api 日志中 `ONLYOFFICE_FILE_BASE_URL` 实际为 `http://api:8000`
- 上传和生成目录会 24 小时清理
- `cleanup` 容器正在运行
- OnlyOffice 当前 `JWT_ENABLED=false`，确认只有内网可访问 OnlyOffice
- 当前 job_store 是内存版，确认接受服务重启后任务状态丢失
