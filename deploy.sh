#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

fail() {
    printf '部署失败：%s\n' "$*" >&2
    exit 1
}

case "${1:-}" in
    '') [[ $# -eq 0 ]] || fail '用法：./deploy.sh [--demo]' ;;
    --demo)
        [[ $# -eq 1 ]] || fail '用法：./deploy.sh [--demo]'
        export DEEPSEEK_API_KEY=''
        printf '部署模式：演示模式（不调用模型）。\n'
        ;;
    -h|--help)
        printf '用法：./deploy.sh [--demo]\n默认从当前进程环境读取 DEEPSEEK_API_KEY；--demo 无需密钥。\n'
        exit 0
        ;;
    *) fail '用法：./deploy.sh [--demo]' ;;
esac

if [[ "${1:-}" != --demo ]]; then
    [[ -n "${DEEPSEEK_API_KEY:-}" ]] || fail '当前进程未读取到 DEEPSEEK_API_KEY。请确认系统配置已在当前会话生效并 export；使用 sudo 时需保留该变量。仅演示请运行 ./deploy.sh --demo。'
    export DEEPSEEK_API_KEY
    printf '已检测到环境变量 DEEPSEEK_API_KEY，将传入运行容器。\n'
fi

command -v docker >/dev/null 2>&1 || fail '请先安装 Docker 和 Docker Compose 插件。'
docker info >/dev/null 2>&1 || fail '无法连接 Docker，请启动 Docker 并确认当前用户有访问权限。'
docker compose version >/dev/null 2>&1 || fail '请安装 Docker Compose 插件（docker compose）。'

# Only use the invoking process environment, never a project .env file.
# Credentials are inherited by Compose, not passed as CLI arguments/build args.
COMPOSE=(docker compose --env-file /dev/null --project-directory "$PROJECT_DIR" -p psyclient -f "$PROJECT_DIR/compose.yaml")
UP_HELP="$("${COMPOSE[@]}" up --help)"
[[ "$UP_HELP" == *--wait-timeout* ]] || fail '请升级 Docker Compose 至支持 --wait-timeout 的版本。'

# Match the host user so the bind-mounted SQLite directory stays writable.
export PSYCLIENT_UID="$(id -u)"
export PSYCLIENT_GID="$(id -g)"
mkdir -p "$PROJECT_DIR/out"
[[ -w "$PROJECT_DIR/out" ]] || fail '当前用户无法写入 out/，请检查目录权限。'
if [[ -e "$PROJECT_DIR/out/sessions.sqlite3" && ! -w "$PROJECT_DIR/out/sessions.sqlite3" ]]; then
    fail '当前用户无法写入 out/sessions.sqlite3，请检查数据库权限。'
fi

# --quiet validates without printing resolved API credentials.
"${COMPOSE[@]}" config --quiet
printf '正在构建 PsyCLIENT 镜像……\n'
"${COMPOSE[@]}" build psyclient

printf '正在启动服务并等待健康检查……\n'
if ! "${COMPOSE[@]}" up -d --no-build --wait --wait-timeout 120 psyclient; then
    "${COMPOSE[@]}" ps >&2 || true
    "${COMPOSE[@]}" logs --tail 80 psyclient >&2 || true
    fail '服务未能正常启动，请检查上述日志及宿主机 7007 端口占用情况。'
fi

printf '\n部署成功！\n访问地址：http://localhost:7007\nAPI 文档：http://localhost:7007/docs\n数据目录：%s/out\n' "$PROJECT_DIR"
printf '查看日志：docker compose -p psyclient logs -f psyclient\n'
