# Nexent 云端部署问题分析与稳定版本方案

## 1. 文档目的与结论

本文记录本地 Docker 部署与华为云 ECS 部署出现的界面差异，并给出一套可长期维护的部署方案。

当前最可能的根因不是华为云 ECS，也不是 OAuth 本身，而是**数据库迁移、前端镜像和后端镜像没有使用同一个 Nexent 版本**：

~~~text
云端数据库执行了较新的菜单迁移
        +
云端仍运行旧的 v2.7.0 前端静态资源
        ↓
旧前端检查 /chat，但数据库权限已经变成 /workbench（或只保留 /newchat）
        ↓
侧边栏和首页的“开始问答”被权限过滤；剩余按钮的布局问题可能同时暴露
~~~

这是一条由代码结构支持的高概率、可复现路径；目前没有直接读取华为云 ECS 的容器、数据库或浏览器 Network，因此不能把它表述为已经完成的云端实测结论。部署前应按本文第 7 节完成确认。

## 2. 已观察到的现象

在相同管理员邮箱的前提下：

- 本地部署有“开始问答”侧边栏入口和首页按钮。
- 华为云在线部署缺少该侧边栏入口和首页“开始问答”按钮。
- 云端首页剩余按钮显示粘连或重叠。
- 两套环境的截图都显示旧版展开式侧边栏和 <code>v2.7.0</code> 风格页面。

需要注意：邮箱地址相同不等于两个部署中的账号是同一个权限主体。Nexent 的权限链路是 Supabase 用户 ID → 租户/角色 → <code>role_permission_t</code>，应以当前部署返回的 <code>user_role</code>、<code>tenant_id</code> 和 <code>accessibleRoutes</code> 为准。

## 3. 本地部署版本核实

### 3.1 版本结论

本地仓库当前：

| 项目 | 值 |
| --- | --- |
| 官方版本 | <code>v2.7.0</code> |
| 本地提交 | <code>89d927440688b5668c8bbaca0316b67a66584bc0</code> |
| 本地分支状态 | <code>develop</code>，工作树有既有改动；本地提交与 <code>v2.7.0</code> tag 一致 |
| 本地仓库相对 <code>origin/develop</code> | 落后 64 个提交（远程引用最后于 2026-10-17 更新） |
| 本地缓存的 <code>origin/develop</code> | <code>9ee52bce44ec6647c3d831c4a7bc5bf2d768ca68</code>；其 <code>VERSION</code> 仍为 <code>v2.7.0</code>，但已包含未单独发布的前端/SQL 变化 |
| 本地 Docker 日志中的 APP version | <code>v2.7.0</code> |

本机 <code>nexent-config</code> 和 <code>nexent-runtime</code> 日志在最近启动记录中均写出 <code>APP version is: v2.7.0</code>；本地生成的部署环境中 MCP 镜像也使用 <code>v2.7.0</code>。本次检查未能连接本机 Docker socket，因此没有把容器 image ID 当作独立证据；版本号由仓库 tag、<code>VERSION</code> 文件和运行日志共同确认。

可核验链接：

- [Nexent 官方 v2.7.0 tag](https://github.com/ModelEngine-Group/nexent/tree/v2.7.0)
- [本地版本文件 VERSION](../../VERSION)
- [本地 Docker 配置日志](/Users/oyster/nexent-data/logs/config/nexent_config.log)
- [本地 Docker 运行时日志](/Users/oyster/nexent-data/logs/runtime/nexent_runtime.log)
- [本地对应提交 89d927440688…](https://github.com/ModelEngine-Group/nexent/commit/89d927440688b5668c8bbaca0316b67a66584bc0)
- [官方 Docker 安装文档](https://modelengine-group.github.io/nexent/zh/quick-start/installation.html)

日志文件只用于本机核验，不应上传到公开仓库；本文不记录任何密码、JWT、API key 或数据库连接信息。

## 4. 为什么会出现“数据库更新了、前端没有更新”

### 4.1 前端权限键在不同提交中发生了变化

本地 <code>v2.7.0</code> 前端的旧逻辑：

- 侧边栏把“开始问答”配置为路由权限键 <code>/chat</code>，实际点击后跳转 <code>/newchat</code>。
- 首页快捷按钮也检查 <code>/chat</code> 权限。
- 菜单和快捷按钮都根据后端返回的 <code>accessibleRoutes</code> 过滤。

对应代码：

- [v2.7.0 SideNavigation.tsx](https://github.com/ModelEngine-Group/nexent/blob/v2.7.0/frontend/components/navigation/SideNavigation.tsx)
- [v2.7.0 首页 page.tsx](https://github.com/ModelEngine-Group/nexent/blob/v2.7.0/frontend/app/%5Blocale%5D/page.tsx)

之后的 <code>develop</code> 提交 <code>45a56a0cb3aa3c844d37a0e30121b08279f12d38</code> 将前端权限键改为 <code>/newchat</code>，并删除旧 <code>/chat</code> 页面；同一提交还包含聊天菜单迁移相关 SQL。可查看：

- [聊天迁移提交 45a56a0](https://github.com/ModelEngine-Group/nexent/commit/45a56a0cb3aa3c844d37a0e30121b08279f12d38)
- [该提交的 SideNavigation.tsx](https://github.com/ModelEngine-Group/nexent/blob/45a56a0cb3aa3c844d37a0e30121b08279f12d38/frontend/components/navigation/SideNavigation.tsx)
- [该提交的首页 page.tsx](https://github.com/ModelEngine-Group/nexent/blob/45a56a0cb3aa3c844d37a0e30121b08279f12d38/frontend/app/%5Blocale%5D/page.tsx)

旧版前端没有把 <code>/chat</code> 与 <code>/newchat</code> 做完整的权限别名。因此在数据库只返回新权限键时，旧版不仅可能隐藏入口，直接访问 <code>/newchat</code> 也可能被路由守卫判定为无权并返回首页。

### 4.2 SQL 迁移会改变菜单权限数据

远程 <code>develop</code> 中的迁移 <code>v2.7.1_002_migrate_chat_menu_to_workbench.sql</code> 执行：

~~~sql
UPDATE nexent.role_permission_t
SET permission_subtype = '/workbench'
WHERE permission_category = 'VISIBILITY'
  AND permission_type = 'LEFT_NAV_MENU'
  AND permission_subtype = '/chat';
~~~

链接：[v2.7.1_002_migrate_chat_menu_to_workbench.sql](https://github.com/ModelEngine-Group/nexent/blob/9ee52bce44ec6647c3d831c4a7bc5bf2d768ca68/deploy/sql/migrations/v2.7.1_002_migrate_chat_menu_to_workbench.sql)

这里的 <code>v2.7.1</code> 是迁移文件名，不代表已经发布了名为 <code>v2.7.1</code> 的正式应用版本；当前 <code>origin/develop</code> 的 <code>VERSION</code> 仍是 <code>v2.7.0</code>。因此不能只看文件名，也不能只修改 <code>VERSION</code> 文件来“修复”版本关系。

上述 <code>develop</code> 文件内容依据本地已抓取的 <code>origin/develop</code> 固定提交核对；它只用于问题分析，不应被当作生产版本承诺。

### 4.3 当前 Compose 设计允许 SQL 与 Web 镜像错配

生产 Compose 中：

- <code>nexent-config</code> 把宿主机 <code>deploy/sql</code> 目录挂载进容器，并以 <code>NEXENT_SQL_STARTUP_MODE=migrate</code> 执行迁移。
- <code>nexent-web</code> 使用独立的 <code>NEXENT_WEB_IMAGE</code>，不挂载前端源代码。
- 迁移脚本会扫描挂载目录中的 SQL 文件并按版本排序执行。
- 镜像来源文件通常使用 <code>APP_VERSION</code> 生成镜像 tag。

这意味着服务器上执行 <code>git pull</code> 或替换 SQL 文件，可能先改变数据库；已经存在的同名 Web 镜像不会因此自动重新构建或更新。相关代码：

- [生产 Compose](https://github.com/ModelEngine-Group/nexent/blob/9ee52bce44ec6647c3d831c4a7bc5bf2d768ca68/deploy/docker/compose/docker-compose.prod.yml)
- [SQL 迁移执行器](https://github.com/ModelEngine-Group/nexent/blob/9ee52bce44ec6647c3d831c4a7bc5bf2d768ca68/deploy/common/run-sql-migrations.sh)
- [通用镜像来源配置](https://github.com/ModelEngine-Group/nexent/blob/9ee52bce44ec6647c3d831c4a7bc5bf2d768ca68/deploy/env/image-source.general.env)
- [中国大陆镜像来源配置](https://github.com/ModelEngine-Group/nexent/blob/9ee52bce44ec6647c3d831c4a7bc5bf2d768ca68/deploy/env/image-source.mainland.env)

## 5. 其他可能原因与判断边界

### 5.1 OAuth 不是直接原因

OAuth 只负责第三方登录流程；Huawei provider 使用 UniPortal/W3 OAuth 接口，不等同于华为云 ECS IAM 登录。<code>OAUTH_LOGIN_MODE</code> 不会直接决定“开始问答”菜单是否显示。

OAuth 可能间接造成差异：

- 两个环境的同一邮箱对应不同 Supabase user ID；
- 用户进入了不同租户或不同 <code>user_role</code>；
- 某些首次绑定或尚未建立租户的 OAuth 用户路径会先按普通 <code>USER</code> 处理；真正的新 OAuth 身份完成注册时，角色还会受邀请码类型影响；
- 当前角色的 <code>role_permission_t</code> 中没有对应菜单。

相关链接：[OAuth 环境变量示例](https://github.com/ModelEngine-Group/nexent/blob/9ee52bce44ec6647c3d831c4a7bc5bf2d768ca68/deploy/env/.env.example)、[OAuth provider 定义](https://github.com/ModelEngine-Group/nexent/blob/9ee52bce44ec6647c3d831c4a7bc5bf2d768ca68/backend/consts/oauth_providers.py)。

### 5.2 <code>SU</code> 角色需要单独确认

历史权限种子中，<code>SU</code> 的菜单集合与 <code>ADMIN/DEV/USER/SPEED</code> 不完全相同；而本次迁移只更新已有的 <code>/chat</code> 行，不能自动为没有旧聊天权限的角色补出 <code>/workbench</code>。因此 <code>SU</code> 可能合法地同时没有聊天相关入口。不能仅凭“管理员”这个称呼判断权限；请以云端 API 返回的实际 <code>accessibleRoutes</code> 为准。

### 5.3 首页按钮重叠不能仅凭源码定性

首页使用 Ant Design <code>Row/Col</code> 响应式布局。权限过滤后只剩两个按钮时，云端如果加载了不匹配的 CSS/JS chunk、存在旧缓存、容器宽度不同或样式未完整加载，可能出现按钮贴合/重叠。源码只能支持“可能”，不能证明必然原因；应在浏览器 DevTools 的 Network 和 Computed 样式中确认。

## 6. 推荐方案：固定基线、镜像不可变、受控升级

你的“确定一个可用版本 → fork 到自己的 GitHub → 部署到华为云 → 后续再合并官方更新”的思路是正确的。建议具体化为：

> **生产环境固定一个 tag/commit；数据库、后端、前端和附属镜像必须来自同一版本；自有镜像使用不可变 tag 或 digest；官方更新先进入测试环境，再迁移到生产。**

### 6.1 生产基线建议

以当前本地已验证的官方 <code>v2.7.0</code> 作为第一版生产基线，前提是云端数据库尚未执行更高版本迁移。不要直接跟踪 <code>develop</code>，因为当前 <code>develop</code> 虽然 <code>VERSION</code> 仍为 <code>v2.7.0</code>，但已经包含尚未作为正式版本发布的前端和 SQL 迁移变更。

如果云端数据库已经执行 <code>v2.7.1_002</code> 或其他新迁移，**不要直接降级 Web 镜像、删除迁移记录或手工改权限表**。应先备份数据库，再部署与当前数据库兼容的新前端/后端，或让开发团队提供完整匹配的正式版本。

### 6.2 Fork 与冻结版本

在干净目录操作，不要在当前有大量既有改动的工作树上直接切换版本：

~~~bash
git clone https://github.com/<your-account>/nexent.git
cd nexent
git fetch --tags
git switch -c production-v2.7.0 v2.7.0
git push -u origin production-v2.7.0

# 部署前记录并核对
git rev-parse HEAD
cat VERSION
~~~

应得到提交 <code>89d927440688b5668c8bbaca0316b67a66584bc0</code> 和版本 <code>v2.7.0</code>。生产服务器只从这个固定分支、固定 commit 或发布包部署，不执行无审查的 <code>git pull</code>。

### 6.3 镜像策略

有两种可接受的做法：

1. **未修改官方代码**：使用与 <code>v2.7.0</code> 完整匹配的官方镜像，并显式固定所有组件的 tag。
2. **修改了 fork 代码**：从同一个 commit 构建 backend、web、data-process、MCP，以及部署所选择的 sandbox/terminal 等镜像，全部推送到华为云 SWR，使用例如 <code>v2.7.0-oyster.1</code> 的独立 tag；不要覆盖官方 <code>v2.7.0</code>，也不要使用 <code>latest</code>。

Compose 中至少应核对 <code>NEXENT_IMAGE</code>、<code>NEXENT_WEB_IMAGE</code>、<code>NEXENT_DATA_PROCESS_IMAGE</code>、<code>NEXENT_MCP_DOCKER_IMAGE</code> 等引用。更严格的做法是记录每个镜像 digest，确保同一 tag 被替换后也能追溯实际内容。

仓库提供的部署入口和离线包说明见：[README_CN.md Docker 部署说明](https://github.com/ModelEngine-Group/nexent/blob/v2.7.0/README_CN.md)。华为云网络环境可选择大陆镜像源，或先推送到 SWR 再部署；镜像源变化不应改变应用版本。

部署脚本支持显式指定版本、组件、生产端口策略和镜像源。下面是示例命令，正式执行前应先在测试机验证，并把镜像前缀替换为自己的 SWR 地址：

~~~bash
bash deploy.sh --defaults docker \
  --image-registry-prefix swr.cn-<region>.myhuaweicloud.com/<project>/nexent \
  --version v2.7.0 \
  --components infrastructure,application,data-process,supabase \
  --port-policy production \
  --image-source mainland
~~~

如需进入交互式配置，将 <code>--defaults</code> 改为 <code>--config</code>；<code>docker</code> 必须紧跟根脚本的模式参数，位于 Docker 部署选项之前。

如果使用自建镜像，应在部署前通过项目的构建/推送流程把所有应用镜像推送到 SWR，并确认它们都来自同一个 commit；离线包包装脚本另有 <code>--push-images</code> 选项，但源码仓库的 <code>deploy/deploy.sh</code> 不直接提供该选项。若直接使用官方镜像，则不要把自建镜像和官方同名 tag 混用。

### 6.4 华为云 ECS 部署原则

- 使用 <code>production</code> 端口策略；公网通常只暴露 Nginx/HTTPS，数据库、Redis、Elasticsearch、MinIO、Supabase 内部端口不对公网开放。
- 把持久化目录放在独立数据盘，并固定 <code>ROOT_DIR</code>、上传目录和备份目录。
- 部署前备份 PostgreSQL、MinIO 和 Elasticsearch 需要保留的数据。
- 记录以下“发布清单”：Git commit、<code>VERSION</code>、每个镜像 tag/digest、SQL 文件 checksum、部署时间、备份位置和回滚联系人。
- 首次部署和每次升级都执行健康检查与首页/侧边栏冒烟测试。

### 6.5 重新部署与数据保留

重新部署本身不等于删除数据。生产 Compose 使用持久化挂载，主要数据位置包括：

| 数据 | 默认持久化位置 |
| --- | --- |
| Nexent 业务数据库（租户、角色、智能体、会话等） | `${ROOT_DIR}/postgresql/data` |
| Supabase 认证数据库（账号、登录身份等） | `${ROOT_DIR}/volumes/db/data` |
| MinIO 文件和对象 | `${ROOT_DIR}/minio/data` |
| Elasticsearch 索引 | `${ROOT_DIR}/elasticsearch` |
| Redis 数据 | `${ROOT_DIR}/redis` |
| 项目配置、技能和脚本 | `${ROOT_DIR}/project-config`、`${ROOT_DIR}/skills`、`${ROOT_DIR}/scripts` |
| 用户文件/工作目录 | `${NEXENT_USER_DIR}` 及 `nexent-agent-workspace` named volume |

因此，下列操作通常只会重建容器，不会清空上述数据：

- 拉取或构建新镜像后重新创建容器；
- `docker compose up -d --force-recreate`；
- 使用 `bash uninstall.sh --delete-volumes false` 停止并删除容器后再部署。

但容器重建时 `nexent-config` 仍可能按 `NEXENT_SQL_STARTUP_MODE=migrate` 执行挂载目录中的新 SQL；所以“数据文件没被删除”不等于“数据库状态完全没有变化”，迁移前仍必须备份并审查版本。

下列情况可能导致数据被删除，或让新实例看起来像“空库”：

- 使用 `bash uninstall.sh --delete-volumes true`、`--remove-volumes` 或 `delete-all`；
- 执行 `docker compose down -v`；
- 删除/格式化 ECS 数据盘或 `ROOT_DIR` 下的数据目录；
- 新部署使用了不同的 `ROOT_DIR`、`NEXENT_USER_DIR` 或不同的 Compose 项目/volume 名称；
- 没有保留原来的 `deploy/env/.env`，导致数据库密码、`JWT_SECRET`、Supabase 密钥等发生变化；
- 数据库已经执行新迁移，却强行用旧 SQL/旧镜像回退。

“换了目录”有时不会立即删除旧数据，但新容器会连接到空目录，表现上仍像数据丢失。因此部署前必须记录并核对云端原有的 `ROOT_DIR`、`NEXENT_USER_DIR`、`.env` 和 Docker volume 名称。

最安全的操作顺序是：

1. 先停止写入并创建华为云 EVS 快照；同时做 PostgreSQL（业务库和 Supabase 认证库）逻辑备份，必要时备份 MinIO 对象。
2. 只读核对原目录、volume、镜像和迁移记录；不要先运行卸载或删除命令。
3. 在保留原目录和 `.env` 的前提下，对齐同一 commit 的前端、后端、数据处理和 MCP 镜像。
4. 重新启动后验证原管理员登录、租户、知识库文件、智能体和会话，再考虑清理旧容器。

特别是：如果云端已经执行 `v2.7.1_002_migrate_chat_menu_to_workbench.sql`，这属于数据库状态变化，不应通过删除迁移记录或直接降级镜像来回滚；应保留数据库，部署能识别当前权限键的匹配应用版本，或先在数据库备份副本上测试恢复。

### 6.6 部署后查看数据

先在 ECS 上确认实际路径和挂载关系，不要假设云端路径与本机 `/Users/oyster/nexent-data` 相同：

~~~bash
cd /path/to/nexent
grep -E '^(ROOT_DIR|NEXENT_USER_DIR)=' deploy/env/.env
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
docker inspect nexent-postgresql --format '{{range .Mounts}}{{println .Source "->" .Destination}}{{end}}'
docker inspect supabase-db-mini --format '{{range .Mounts}}{{println .Source "->" .Destination}}{{end}}'
~~~

确认 `ROOT_DIR` 后，可以查看目录占用情况（只读）：

~~~bash
sudo du -sh <ROOT_DIR>/postgresql <ROOT_DIR>/volumes/db \
  <ROOT_DIR>/minio <ROOT_DIR>/elasticsearch <ROOT_DIR>/redis \
  <ROOT_DIR>/project-config 2>/dev/null
~~~

业务库中的账号关联、知识库、会话和智能体元数据应通过 PostgreSQL 查询，而不是直接阅读 PostgreSQL 的二进制数据文件：

~~~bash
docker exec -it nexent-postgresql sh -lc \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
~~~

进入 `psql` 后可执行只读查询，例如：

~~~sql
SELECT count(*) AS user_tenants FROM nexent.user_tenant_t;
SELECT count(*) AS knowledge_bases FROM nexent.knowledge_record_t;
SELECT count(*) AS conversations FROM nexent.conversation_record_t;
SELECT count(*) AS agents FROM nexent.ag_tenant_agent_t;
SELECT migration_id, app_version, status, executed_at
FROM nexent.schema_migrations
ORDER BY executed_at DESC
LIMIT 20;
~~~

Supabase 认证账号在独立数据库中：

~~~bash
docker exec -it supabase-db-mini sh -lc \
  'psql -U postgres -d "$POSTGRES_DB"'
~~~

进入后可用 `SELECT count(*) FROM auth.users;` 查看账号数量。密码、JWT 和连接密钥不要粘贴到聊天、工单或公开仓库中。

知识库原始文件和生成对象保存在 MinIO。`<ROOT_DIR>/minio/data` 下的文件名和目录结构不是面向用户的文档目录，不要手工移动、重命名或删除；优先通过 Nexent 界面查看，或在 Docker 内网中使用受控的 MinIO 客户端。生产环境不要把 MinIO 的 9000/9001 端口直接暴露到公网。

Elasticsearch 保存检索索引，Redis 主要保存缓存和队列状态；它们的底层文件也不应直接编辑。需要检查时，优先使用容器日志、应用接口或只读管理命令。Docker named volume 可这样确认：

~~~bash
docker volume ls --format '{{.Name}}' | grep -E 'nexent|db-config'
docker volume inspect nexent-agent-workspace
~~~

任何查看操作都不要使用 `docker volume rm`、`docker compose down -v`、`rm -rf <ROOT_DIR>` 或 SQL 的 `UPDATE/DELETE/DROP`。如果要导出或迁移数据，应先做备份，再使用 `pg_dump`、MinIO 备份工具或华为云 EVS 快照。

### 6.7 如何理解“数据持久化”示意图

示意图中的 `{dataDir}` 是占位符，不是要原样输入的目录；它表示部署配置中的数据根目录。`ROOT_DIR` 改变后，PostgreSQL、Elasticsearch、Redis、MinIO 和 Supabase 的实际数据位置都会随之改变。图中的“卷名”是 Docker 识别的存储名称，“默认主机路径”是该存储映射到 ECS 文件系统后的路径。

不同 Nexent 版本的 Compose 实现可能不同：图中使用的是类似 `nexent-postgresql-data` 的 Docker named volume，而当前本地 `v2.7.0` Compose 主要使用 `${ROOT_DIR}/postgresql/data`、`${ROOT_DIR}/elasticsearch`、`${ROOT_DIR}/redis`、`${ROOT_DIR}/minio/data` 和 `${ROOT_DIR}/volumes/db/data` 这样的 bind mount，并把代理运行时工作区单独放在 `nexent-agent-workspace` named volume。因此，实际部署时应以 ECS 上 `docker inspect` 的挂载结果为准，不要仅凭示意图推断路径。

## 7. 迁移到稳定方案前的只读核验

在华为云 ECS 上先执行以下检查；命令只读取元数据和日志，不修改数据库：

~~~bash
docker inspect nexent-web \
  --format 'ref={{.Config.Image}} id={{.Image}} created={{.Created}}'
docker inspect nexent-config \
  --format 'ref={{.Config.Image}} id={{.Image}} created={{.Created}}'

docker logs nexent-config 2>&1 | \
  grep -E 'v2\.7\.1_002|sql-migrations|migration check'
~~~

登录后在浏览器 Network 中查看 <code>/api/user/current_user_info</code>，只记录以下脱敏字段：

~~~text
data.user.user_role
data.user.tenant_id
data.user.accessibleRoutes
~~~

再查看 <code>/api/tenant_config/deployment_version</code>，记录 <code>app_version</code>、<code>enable_agent_workbench</code> 和 <code>hide_home_page</code>。如能访问数据库，也只读查询迁移记录：

~~~bash
docker exec -i nexent-postgresql psql -U <db-user> -d <db-name> -c "
SELECT migration_id, app_version, status, executed_at
FROM nexent.schema_migrations
WHERE migration_id LIKE 'v2.7.1%'
ORDER BY migration_id;
"
~~~

判定方式：

| 结果 | 判断 |
| --- | --- |
| <code>accessibleRoutes</code> 有 <code>/newchat</code> 或 <code>/workbench</code>，旧 Web 镜像仍为 <code>v2.7.0</code> | 高度疑似前后端/SQL 错配 |
| <code>user_role=SU</code>，且没有聊天相关路由 | 先按角色权限设计排查 |
| 有 <code>/chat</code> 仍不显示 | 清理浏览器/CDN 缓存，检查混合 JS chunk 和前端运行时配置 |
| 数据库已有 <code>v2.7.1_002</code> | 不要直接回退到旧 SQL/旧前端，先找兼容版本 |
| 没有新迁移，镜像和 SQL 都是 <code>v2.7.0</code> | 再排查角色、配置开关、缓存和 CSS 加载 |

## 8. 官方更新时的受控流程

1. 在 fork 中添加官方仓库为 <code>upstream</code>，获取 tag/commit，不直接把 <code>develop</code> 合入生产。
2. 建立 <code>staging/&lt;目标版本&gt;</code> 分支，逐项审查 frontend、backend、SQL migration、镜像构建和配置变化。
3. 用生产数据的脱敏副本或测试租户验证登录、权限、开始问答、知识库、Agent 运行和文件上传。
4. 为全部组件构建同一版本的镜像，推送到 SWR，记录 tag 与 digest。
5. 生产维护窗口前备份数据库和对象存储，确认迁移是单向且可接受的；执行迁移后再切换 Web/backend 镜像。
6. 完成冒烟测试并保存部署清单。若迁移不可逆，应用镜像回滚不能代替数据库恢复；需要预先准备数据库恢复方案。

不要把“服务器上的代码更新”理解为“正在运行的 Docker 服务自动更新”：<code>git pull</code> 只改仓库文件；镜像必须重新构建、推送/拉取并重建容器；SQL 卷挂载则可能在容器重启时先执行迁移，正是本次错配风险的来源。

## 9. 责任与处理建议

- 如果严格按照官方某个正式版本的完整部署包操作，却得到新 SQL 与旧前端镜像混合，主要是发布/版本配套管理问题，应反馈开发团队并提供镜像引用、commit、迁移日志和 API 返回值。
- 如果部署时混用了 <code>develop</code> 的 SQL、历史镜像或手工改过配置，则属于部署版本混用；修复重点是恢复整套版本一致性。
- 用户侧短期可做的是固定可用基线、使用自有不可变镜像、备份后受控升级；不建议直接编辑 <code>role_permission_t</code>、删除 migration 记录或强行回滚数据库。

## 10. 最终建议

先在 ECS 完成第 7 节核验。如果数据库没有高于 <code>v2.7.0</code> 的迁移，建议以官方 <code>v2.7.0</code>（提交 <code>89d927440688…</code>）建立 fork 的 <code>production-v2.7.0</code> 基线，并使用同一版本的全套镜像和 SQL 重新部署或重建 Web。若数据库已有新迁移，则保留数据库，改为部署兼容新权限键的完整前端/后端版本，并要求开发团队给出明确的正式版本号和镜像清单。

这样既能立即恢复稳定使用，也能把后续官方更新变成可审查、可测试、可回溯的版本管理流程。
