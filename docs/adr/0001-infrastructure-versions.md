# ADR-0001: Local Infrastructure Image Versions

- 状态：Accepted（MinIO 通过官方镜像站二进制本地构建）
- 日期：2026-12-01
- 关联：`infra/versions.env`、`scripts/check-versions.sh`

## 背景

DataPivot 需要一套可本地一键启动的基础设施。所有镜像必须固定版本，禁止在提交的 Compose 文件中使用浮动的 `latest` 标签，以保证可复现与可审计。

当前机器（Windows 11 + Docker Desktop 27.5.1）无法直连 Docker Hub；Docker Desktop 配置了镜像加速器，但镜像站对部分仓库限流或缺失。

## 决策

| 组件 | 镜像 | 版本 | 来源/验证 |
|---|---|---|---|
| PostgreSQL + pgvector | `pgvector/pgvector` | `pg16` | 镜像站 manifest 验证通过；`postgres:16-alpine` 不含 vector 扩展，故改用官方 pgvector 镜像 |
| MySQL 源库 | `mysql` | `8.4` | Docker Hub / 镜像站 manifest 验证通过 |
| Redis | `redis` | `7-alpine` | Docker Hub / 镜像站 manifest 验证通过 |
| Apache Doris FE | `apache/doris` | `fe-3.1.4` | 镜像站 tag 列表与 manifest 验证通过（3.x 最新稳定） |
| Apache Doris BE | `apache/doris` | `be-3.1.4` | 镜像站 tag 列表与 manifest 验证通过 |
| DolphinScheduler Master | `apache/dolphinscheduler-master` | `3.4.3` | 本地镜像已拉取；真实 DS 调度 E2E 通过 |
| DolphinScheduler Worker | `apache/dolphinscheduler-worker` | `3.4.3` | 同上 |
| DolphinScheduler API | `apache/dolphinscheduler-api` | `3.4.3` | 同上 |
| DolphinScheduler Alert | `apache/dolphinscheduler-alert-server` | `3.4.3` | 镜像已拉取；full profile 可启动 |
| DolphinScheduler Tools | `apache/dolphinscheduler-tools` | `3.4.3` | 已用于初始化 DS 元数据库 |
| MinIO | `minio/minio` | `RELEASE.2025-04-22T22-12-26Z` | 官方中国镜像站归档二进制（sha256 校验）本地构建；Compose 健康、后端上传验证通过 |

### 为什么 DolphinScheduler 使用组件镜像

官方 3.x 将 API/Master/Worker/Alert 拆分为独立镜像；`apache/dolphinscheduler` 主仓库在镜像站仅缓存到 2.0.7。因此 full profile 使用组件镜像，而不是单一镜像。`DOLPHINSCHEDULER_IMAGE` 保留为 tools 镜像变量，供 DB 初始化使用。

### 为什么 Doris 固定 3.1.4

项目规格约束为 Apache Doris 3.x 最新稳定版；镜像站 tag 列表中 3.x 最新稳定为 `3.1.4`。4.x 已出现，但不在本版规格范围内，后续升级需单独评审。

## 已知约束

- 镜像以 `linux/amd64` 为主；Windows 11 + Docker Desktop（WSL2）需 ≥ 8 GB 内存（lite）/ ≥ 14 GB（full）。
- Doris FE/BE 需要固定网络与静态地址，Compose 中使用 `172.29.0.0/24`（`172.28.0.0/24` 与本机现有 Docker 网络冲突）。
- DolphinScheduler full profile 资源占用高，冷启动慢；lite 默认不启动。
- MinIO 由 `make minio-image` 从官方中国镜像站下载归档二进制并本地构建；首次执行下载约 114 MB。

## 升级流程

1. 在镜像站/Docker Hub 确认目标 tag 存在且 amd64 manifest 可拉取。
2. 更新 `infra/versions.env`。
3. 运行 `bash scripts/check-versions.sh`（本地已构建的 MinIO 镜像会被识别为 OK）。
4. 运行 `make up-infra-lite && bash scripts/smoke-infra.sh`。
5. 更新本 ADR 的版本表与验证日期。
6. 提交变更。

## 后果

- 所有镜像版本可审计；升级需要显式修改 `versions.env`。
- MinIO 通过官方二进制本地构建解决，仍保持 S3 兼容与固定版本；无需修改对象存储适配器代码。
