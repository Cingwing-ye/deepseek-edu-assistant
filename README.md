# deepseek-edu-assistant

基于 DeepSeek 大模型 + FastAPI + MySQL 的教育问答后端基础项目。

## 项目结构

```text
app/
├── main.py              # FastAPI 应用入口、启动钩子
├── config.py            # 环境变量配置
├── database.py          # SQLAlchemy engine / Session / init_db
├── models.py            # User、Message 表模型
├── schemas.py           # 请求与响应 Pydantic 模型
├── api/routes.py        # /api/health、/api/chat
└── services/deepseek.py # DeepSeek 官方 API 调用封装
```

## 本地运行

1. 安装依赖：

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. 复制配置并填写 API Key 与 MySQL 连接信息：

```bash
copy .env.example .env
```

3. 在 MySQL 中创建数据库（表会在应用启动时自动创建）：

```sql
CREATE DATABASE IF NOT EXISTS ds_edu
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

4. 启动服务：

```bash
uvicorn app.main:app --reload
```

接口文档见 http://127.0.0.1:8000/docs 。

## 接口

- `GET /api/health`：健康检查，返回 `{"status":"ok","service":"..."}`。
- `POST /api/chat`：请求体 `{"message": "什么是勾股定理？"}`；可选传 `user_id`，传入后会向 `messages` 表写入用户提问和助手回答两条记录（该用户须已存在于 `users` 表）。

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "什么是勾股定理？"}'
```

## 说明

- DeepSeek API 使用 OpenAI 兼容协议，默认 `DEEPSEEK_MODEL=deepseek-flash`，可通过 `.env` 切换为 `deepseek-v4-pro` 等官方模型。
- 未配置 `DEEPSEEK_API_KEY` 时 `/api/health` 仍可用，`/api/chat` 返回 503。
- 启动时使用 `Base.metadata.create_all` 建表，仅适合开发阶段；生产环境建议改用 Alembic 迁移。
