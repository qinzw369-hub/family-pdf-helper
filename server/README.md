# family-pdf-helper server

这是“亲友 PDF 助手”的 FastAPI 后端。小程序上传图片或 DOCX 文件后，后端负责生成 PDF，并提供 PDF 下载接口。

## 创建虚拟环境

```bash
cd family-pdf-helper/server
python3.12 -m venv .venv
source .venv/bin/activate
```

## 安装依赖

```bash
pip install -r requirements.txt
```

## 启动服务

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## 测试接口

健康检查：

```bash
curl http://127.0.0.1:8000/health
```

图片转 PDF：

```bash
curl -X POST http://127.0.0.1:8000/convert/images \
  -F "files=@/path/to/one.jpg" \
  -F "files=@/path/to/two.png"
```

DOCX 转 PDF：

```bash
curl -X POST http://127.0.0.1:8000/convert/docx \
  -F "file=@/path/to/document.docx"
```

返回结果里的 `pdf_url` 可以用下面方式下载：

```bash
curl -O http://127.0.0.1:8000/files/example.pdf
```

## 上传限制

- 图片转 PDF 一次最多支持 8 张图片
- 单张图片最大 10MB
- Word 文件最大 30MB，仅支持 `.docx`
- 超限时接口返回 JSON 错误，例如 `{"detail":"单张图片不能超过 10MB。"}`

## 运行 pytest

```bash
cd family-pdf-helper
pytest
```

## Word 转 PDF 转换引擎

后端支持多引擎：

- `DOCX_CONVERTER=auto`：默认，优先 OnlyOffice，高保真转换失败后回退 LibreOffice。
- `DOCX_CONVERTER=onlyoffice`：只使用 OnlyOffice Document Server。
- `DOCX_CONVERTER=libreoffice`：只使用 LibreOffice headless。

OnlyOffice 更适合复杂 Word 高保真转换。LibreOffice 仍作为兜底方案。

## 如何安装 LibreOffice

macOS：

```bash
brew install --cask libreoffice
```

macOS 上建议保留常见中文字体，例如苹方、宋体、黑体、微软雅黑替代字体等。缺少 DOCX 使用的字体时，LibreOffice 会自动替换字体，可能导致分页、行距和排版异常。

Ubuntu：

```bash
sudo apt update
sudo apt install -y libreoffice
```

Ubuntu 服务器建议同时安装中文字体：

```bash
sudo apt update
sudo apt install -y libreoffice fonts-noto-cjk fonts-wqy-zenhei fonts-wqy-microhei
fc-cache -fv
```

Windows：

到 LibreOffice 官网下载安装。

## Word 排版异常排查

如果 Word 转 PDF 成功但分页明显异常，例如一行或几行文字占据一整页，请优先检查字体：

- 服务器是否安装了 DOCX 中使用的字体。
- 是否安装了常见中文字体包。
- DOCX 是否使用了复杂表格、页眉页脚、文本框、特殊行距或特殊页面设置。
- 尽量在 Word 文档中使用常见字体，减少平台字体替换。

当前后端每次 LibreOffice 转换都会使用独立 profile，避免转换状态互相污染。OnlyOffice 更适合复杂 Word 的高保真转换；LibreOffice headless 仍可能与 Microsoft Word 存在排版差异。如果对 Word 高保真要求极高，后续可考虑 Microsoft Word 或商业转换服务。

## 本地 OnlyOffice 测试

启动 OnlyOffice Document Server：

```bash
docker run -i -t -d -p 8080:80 --restart=always onlyoffice/documentserver
```

启动 FastAPI 前设置：

```bash
export DOCX_CONVERTER=onlyoffice
export ONLYOFFICE_CONVERTER_URL=http://127.0.0.1:8080
export ONLYOFFICE_FILE_BASE_URL=https://你的-cloudflare地址
export PUBLIC_BASE_URL=https://你的-cloudflare地址
```

然后启动：

```bash
cd server
source .venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

`ONLYOFFICE_FILE_BASE_URL` 是 OnlyOffice Document Server 拉取源 DOCX 的地址，优先于 `PUBLIC_BASE_URL`。本地用 Cloudflare 隧道时可填写 Cloudflare HTTPS 地址；腾讯云 Docker Compose 部署时推荐填写 `http://api:8000`，让 OnlyOffice 走服务器内网拉取 `ONLYOFFICE_FILE_BASE_URL + /internal/uploads/{filename}`。

`PUBLIC_BASE_URL` 是小程序和外部用户访问后端的正式 HTTPS 地址。

注意：`/internal/uploads/{filename}` 目前仅做安全文件名和目录限制。正式部署建议增加临时 token 或签名保护，避免上传文件被未授权访问。

临时调试接口：

```text
GET /debug/public-url/{filename}
```

它会返回后端拼出的公开 DOCX 访问地址、文件是否存在和文件大小，用来排查 OnlyOffice 是否能通过 `PUBLIC_BASE_URL` 拉取源文件。该接口仅用于联调，上线前可以关闭，或增加临时 token / 签名保护。

## 腾讯云部署准备

正式部署建议准备：

1. 腾讯云服务器
2. Ubuntu
3. Python 3.12
4. FastAPI 运行环境
5. Nginx 反向代理
6. HTTPS 域名
7. 微信小程序 request/uploadFile/downloadFile 合法域名
8. OnlyOffice Document Server
9. 中文字体包
10. 文件定时清理

## 隐私和清理

- 文件仅用于转换
- 不做内容分析
- 不做人脸识别
- 不保存用户资料
- `uploads/` 和 `outputs/` 中超过 24 小时的文件会被清理

服务启动时会清理一次旧文件，每次转换前也会顺手清理一次旧文件。Docker Compose 生产部署还包含独立 `cleanup` 容器，每小时运行 `scripts/cleanup_files.py`，删除超过 24 小时的上传源文件和生成 PDF。
