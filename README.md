# 隔片 · 校园餐饮无线托盘标签干扰消解

堤湾校园餐桌由后厨和餐厅两个桌口交接托盘。旧表常把丢读多且有整段停读的托盘当作交收完成，异类托盘也可能在错桌被扫到。值班员登记实际允许交接的桌道，服务使用已采集的扫描摘要判别异常，异常需要桌口再核对真实实体挂牌，两端可以查签封凭条。

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
curl http://127.0.0.1:18642/health
docker compose down -v --remove-orphans
```

网关 18642、FastAPI 19642、PostgreSQL 18142，OpenAPI 契约 `/openapi.json`。Python 3.11、FastAPI、PostgreSQL、Redis 和 Nginx。Worker 读取 SQL 队列，Redis 保存心跳。进入 `backend` 安装 requirements 并设置 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`、`PROJECT_ID` 可本机启动 API 和 `python -m core.queue_worker`。示例启用 `SEED_DEMO`。admin、operator、viewer 的密码分别为 admin-wangxu-demo、operator-wangxu-demo、viewer-wangxu-demo。主管负责历史与交收，操作员录离线票、摘要及实物复看，三角色读取。

1. 10:30 将 `TRAY-A1` 加入 `CYCLE-D4`，从厨房桌到同类别接餐桌。
2. 10:40 旧标签错为其他类别，提交被拒。
3. 10:45 对实际离线记录 40 次轮询、10 次成功及 280 ms 空白做异常识别。
4. 10:48 普通托盘的另一条记录与历史接近，通过模型签条。
5. 10:50 异常托盘现场重新核对 `TAG-Q01`，附 `TRAY-SIGHT-A`。
6. 10:55 独立核签发 `DESK-101`，无法再往这次交收追加旧记录。

Isolation Forest 在同桌口参照摘要上无监督学习，特征包括丢读率、采样最大空白和波动。固定随机种子 321、80 棵树，至少 24 条参考样本。签条核对标签、当前餐道、同一任务模型和必要的实物复看。所有演示日志为合成离线记录。状态和回执类型见迁移 010/030 和 `domain/receipts.py`。许可证见 LICENSE。
