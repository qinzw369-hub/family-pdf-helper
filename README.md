# 亲友 PDF 助手

`family-pdf-helper` 是一个给亲朋好友使用的微信小程序工具。它可以把多张图片合并成 PDF，也可以把 `.docx` Word 文档转换成 PDF，方便预览、保存、转发和打印。

第一版只追求稳定可用：不做会员系统、不做支付、不做 OCR、不做 PDF 压缩、不做 PDF 拆分，也不接数据库。

## 功能列表

- 多张图片合并成 PDF
- Word/DOCX 转 PDF
- PDF 预览
- PDF 导出和保存引导
- PDF 转发
- PDF 打印引导
- 上传文件和生成文件 24 小时后自动删除

## 上传限制

- 图片转 PDF 一次最多支持 8 张图片
- 建议单张图片不超过 10MB，后端会拒绝超过 10MB 的单张图片
- 建议上传 30MB 以内的 `.docx` 文件，后端会拒绝超过 30MB 的 Word 文件
- 文件超限时后端会返回 JSON 错误，小程序会显示对应错误提示

## 为什么小程序版需要服务器

微信小程序前端只负责选择文件、上传文件、展示状态、预览 PDF、转发 PDF、保存 PDF 和打印引导。真正的 PDF 转换逻辑必须放在服务器后端完成。

原因很简单：

- 小程序本地能力有限，不适合做稳定的 Word 转 PDF。
- Word 转 PDF 需要 OnlyOffice 或 LibreOffice 这类服务端转换引擎。
- 服务器可以统一处理格式检查、文件大小限制和自动清理。

## 项目结构

```text
family-pdf-helper/
├── miniprogram/
│   ├── app.js
│   ├── app.json
│   ├── app.wxss
│   ├── utils/
│   │   └── api.js
│   └── pages/
│       ├── index/
│       ├── image-to-pdf/
│       ├── word-to-pdf/
│       ├── result/
│       └── print-guide/
├── server/
│   ├── main.py
│   ├── converters/
│   ├── utils/
│   ├── uploads/
│   ├── outputs/
│   ├── requirements.txt
│   └── README.md
├── tests/
└── README.md
```

## 后端安装方式

```bash
cd family-pdf-helper/server
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 后端启动方式

```bash
cd family-pdf-helper/server
source .venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

启动后可以访问：

```bash
curl http://127.0.0.1:8000/health
```

## 小程序导入微信开发者工具

使用微信开发者工具导入：

```text
family-pdf-helper/miniprogram
```

本地开发时，小程序默认连接：

```text
http://127.0.0.1:8000
```

配置位置：

```text
miniprogram/utils/api.js
```

## 本地调试注意事项

- 请先启动 FastAPI 后端。
- 微信开发者工具里，本地调试可能需要开启“不校验合法域名、web-view、TLS 版本以及 HTTPS 证书”。
- 微信开发者工具模拟器使用 `http://127.0.0.1:8000`。
- 手机上真机调试时，`127.0.0.1` 指向手机本机，需要把 `miniprogram/utils/api.js` 里的 `BASE_URL` 改成电脑局域网 IP，例如 `http://192.168.x.x:8000`。
- 真机和电脑需要连接同一个局域网，电脑防火墙需要允许手机访问后端端口 `8000`。
- 如果手机无法连接，请先在手机浏览器访问 `http://电脑局域网IP:8000/health`，确认能看到后端健康检查结果。
- 真机调试 HTTP 地址时，开发阶段需要在微信开发者工具中使用调试模式；正式上线必须使用 HTTPS 域名。
- 正式上线时必须改为 HTTPS 域名。

## Word 转 PDF 转换引擎

Word 转 PDF 支持多引擎：

- `DOCX_CONVERTER=auto`：默认，优先 OnlyOffice，高保真转换失败后回退 LibreOffice。
- `DOCX_CONVERTER=onlyoffice`：只使用 OnlyOffice Document Server。
- `DOCX_CONVERTER=libreoffice`：只使用 LibreOffice headless。

OnlyOffice 更适合复杂 Word 高保真转换。LibreOffice 仍作为兜底方案。

macOS 安装：

```bash
brew install --cask libreoffice
```

macOS 上建议保留常见中文字体，例如苹方、宋体、黑体、微软雅黑替代字体等。DOCX 使用的字体如果在机器上不存在，LibreOffice 会自动替换字体，可能导致分页、行距和排版异常。

Ubuntu 安装：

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

Windows 安装：

到 LibreOffice 官网下载安装。

### Word 排版异常排查

如果 Word 转 PDF 成功但分页明显异常，例如一行或几行文字占据一整页，请优先检查：

- 服务器是否安装了 DOCX 中使用的字体。
- 是否安装了常见中文字体包。
- DOCX 是否使用了复杂表格、页眉页脚、文本框、特殊行距或特殊页面设置。
- 尽量在 Word 文档中使用常见字体，减少平台字体替换。

OnlyOffice 更适合复杂 Word 的高保真转换。LibreOffice headless 会尽量还原 Word 排版，但它不是 Microsoft Word；如果对 Word 高保真要求极高，后续仍可考虑 Microsoft Word 或商业转换服务。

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

然后启动后端：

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

Docker Compose 生产部署包含独立 `cleanup` 容器，每小时执行一次清理脚本，删除 `uploads/` 和 `outputs/` 中超过 24 小时的文件。

## 正式上线需要准备

1. 微信小程序账号
2. 云服务器，例如腾讯云轻量服务器或阿里云服务器
3. HTTPS 域名
4. 已安装 LibreOffice 的后端运行环境

上线时还需要：

- 后端部署到云服务器
- `BASE_URL` 改成 HTTPS 正式域名
- 微信公众平台配置 request 合法域名
- 微信公众平台配置 uploadFile 合法域名
- 微信公众平台配置 downloadFile 合法域名

## 隐私说明

- 文件仅用于转换
- 不做内容分析
- 不做人脸识别
- 不保存用户资料
- 上传文件和生成文件 24 小时后自动删除
- 请谨慎上传特别敏感资料

## 打印说明

小程序不保证能直接连接所有打印机。建议先导出 PDF，再使用以下方式打印：

- 转发到电脑微信，在电脑上打开 PDF 后打印
- 转发给打印店或朋友帮忙打印
- 用 WPS、文件管理器或手机系统打开 PDF 后打印
- 如果手机已连接支持手机打印的打印机，可以在系统分享菜单中选择打印

## 常见问题

### 1. 小程序提示无法连接转换服务怎么办？

请确认后端服务已经启动，并检查 `miniprogram/utils/api.js` 里的 `BASE_URL` 是否正确。

### 2. Word 转 PDF 失败怎么办？

请确认服务器已经安装 LibreOffice。如果文件很复杂，转换可能需要一些时间。

### 3. 可以上传很大的文件吗？

第一版限制单个文件最大 20MB。图片一次最多 20 张。

### 4. 文件会一直保存在服务器吗？

不会。文件仅用于转换，上传文件和生成文件 24 小时后自动删除。

## 测试

```bash
cd family-pdf-helper
pytest
```

如果本机没有全局 `pytest`，可以先安装后端依赖：

```bash
cd family-pdf-helper/server
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd ..
pytest
```
