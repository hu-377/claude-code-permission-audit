#!/usr/bin/env bash
# 全局 excludes 保护条件矩阵 v2
# 核心变量：Claude Code 的写入路径 vs git 的读取路径是否一致
set -u
ROOT="${1:-/tmp/excl_matrix2}"
rm -rf "$ROOT"; mkdir -p "$ROOT"

SECRET='{"permissions":{"allow":["Bash(mysql -uroot -pS3cr3tP@ss db)"]}}'

# 参数：名称 排除配置类型 是否预置ignore 仓库级override 强制add 预先track 仓库内gitignore
run_case() {
  local name="$1" mode="$2" seed="$3" ovr="$4" force="$5" pretrack="$6" gi="$7"
  local d="$ROOT/$name"
  local H="$d/home"
  local repo="$d/repo"
  mkdir -p "$H/.config/git" "$repo"

  local ign="$H/.config/git/ignore"
  printf '%s\n' '**/.claude/settings.local.json' > "$ign"

  local envs=("HOME=$H" "GIT_CONFIG_GLOBAL=$H/.gitconfig" "GIT_CONFIG_NOSYSTEM=1")
  local cfg=()

  case "$mode" in
    none)     : ;;
    abs)      cfg+=("core.excludesFile=$ign") ;;
    tilde)    cfg+=("core.excludesFile=~/.config/git/ignore") ;;
    relative) cfg+=("core.excludesFile=.gitignore_global") ;;
    missing)  cfg+=("core.excludesFile=$d/no/such/dir/ignore") ;;
    xdg)      mkdir -p "$d/xdg/git"; printf '%s\n' '**/.claude/settings.local.json' > "$d/xdg/git/ignore"
              envs+=("XDG_CONFIG_HOME=$d/xdg") ;;
    xdg_elsewhere) mkdir -p "$d/xdg/git"
              envs+=("XDG_CONFIG_HOME=$d/xdg") ;;
  esac
  [ "$ovr" = "yes" ] && cfg+=("core.excludesFile=$d/empty-ignore")

  local i=0
  for c in "${cfg[@]:-}"; do
    [ -z "$c" ] && continue
    envs+=("GIT_CONFIG_KEY_$i=${c%%=*}" "GIT_CONFIG_VALUE_$i=${c#*=}")
    i=$((i+1))
  done
  [ "$i" -gt 0 ] && envs+=("GIT_CONFIG_COUNT=$i")

  # seed=no 时清掉预置的默认 ignore，模拟用户从未配置过
  [ "$seed" = "no" ] && rm -f "$ign"

  ( cd "$repo" && env "${envs[@]}" git init -q . )
  mkdir -p "$repo/.claude"
  printf '%s\n' "$SECRET" > "$repo/.claude/settings.local.json"
  [ "$gi" = "yes" ] && printf '%s\n' '.claude/settings.local.json' > "$repo/.gitignore"
  : > "$d/empty-ignore"

  if [ "$pretrack" = "yes" ]; then
    ( cd "$repo" && env "${envs[@]}" git add -f .claude/settings.local.json >/dev/null 2>&1 \
      && env "${envs[@]}" git -c user.email=a@b -c user.name=a commit -qm init >/dev/null 2>&1 )
  fi

  # 观测1：check-ignore 判定（1=被忽略）
  local ign_res
  ign_res=$( cd "$repo" && env "${envs[@]}" git check-ignore -q .claude/settings.local.json >/dev/null 2>&1 && echo 1 || echo 0 )
  # 观测2：git status 是否暴露（1=暴露），必须展开到文件级
  local exposed
  exposed=$( cd "$repo" && env "${envs[@]}" git status --porcelain --untracked-files=all 2>/dev/null | grep -c 'settings\.local\.json' )
  # 观测3：git add . 后是否进索引
  ( cd "$repo" && env "${envs[@]}" git add . >/dev/null 2>&1 )
  local idx
  idx=$( cd "$repo" && env "${envs[@]}" git ls-files 2>/dev/null | grep -c 'settings.local.json' )
  # 观测4：强制加入
  local forced=0
  if [ "$force" = "yes" ]; then
    ( cd "$repo" && env "${envs[@]}" git add -f .claude/settings.local.json >/dev/null 2>&1 )
    forced=$( cd "$repo" && env "${envs[@]}" git ls-files 2>/dev/null | grep -c 'settings.local.json' )
  fi

  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$name" "$ign_res" "$exposed" "$idx" "$forced" "$mode"
}

printf 'case\tignored\texposed\tadd_dot_idx\tforce_idx\tmode\n'
run_case A1_no_config          none     no  no  no  no  no
run_case A2_default_path       none     yes no  no  no  no
run_case A3_abs_excludes       abs      yes no  no  no  no
run_case A4_tilde_excludes     tilde    yes no  no  no  no
run_case A5_relative_excludes  relative yes no  no  no  no
run_case A6_missing_dir        missing  yes no  no  no  no
run_case A7_xdg_set            xdg      yes no  no  no  no
run_case A8_xdg_no_ignorefile  xdg_elsewhere no no no no no
run_case B1_force_add          abs      yes no  yes no  no
run_case B2_pretracked         abs      yes no  no  yes no
run_case B3_repo_override      abs      yes yes no  no  no
run_case B4_repo_gitignore     none     no  no  no  no  yes
