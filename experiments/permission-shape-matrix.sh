#!/usr/bin/env bash
# 命令形态 -> 落盘规则 映射测量 v2
set -u
REPO=/tmp/cclab/shape2
SESS=cct2
OUT=/tmp/cclab/shape_result2.tsv

rm -rf "$REPO"; mkdir -p "$REPO"; cd "$REPO"
git init -q . 2>/dev/null
git config user.email a@b; git config user.name a
echo "# x" > README.md; git add . 2>/dev/null; git commit -qm init 2>/dev/null

boot() {
  tmux kill-session -t $SESS 2>/dev/null; sleep 1
  tmux new-session -d -s $SESS -x 200 -y 55 -c "$REPO" "claude"
  sleep 7
  # 工作区信任
  if tmux capture-pane -t $SESS -p | grep -q "trust this folder"; then
    tmux send-keys -t $SESS Down; sleep 1; tmux send-keys -t $SESS C-m; sleep 4
  fi
  tmux send-keys -t $SESS Escape; sleep 1
  # 切到 manual
  local i m
  for i in 1 2 3 4; do
    m=$(tmux capture-pane -t $SESS -p | grep -oE "(auto|manual|plan|accept edits) mode" | tail -1)
    [ "$m" = "manual mode" ] && break
    tmux send-keys -t $SESS BTab; sleep 2
  done
}

printf 'case\trule\tsecret\tnote\n' > "$OUT"

run_case() {
  local name="$1" prompt="$2" secret="$3"
  rm -f "$REPO/.claude/settings.local.json"
  boot
  tmux send-keys -t $SESS "$prompt"; sleep 2
  tmux send-keys -t $SESS C-m

  local waited=0 hit=0
  while [ $waited -lt 75 ]; do
    sleep 3; waited=$((waited+3))
    if tmux capture-pane -t $SESS -p | grep -q "Do you want to proceed"; then hit=1; break; fi
  done

  local note="ok" rule="(none)" has=0
  if [ $hit -eq 1 ]; then
    if tmux capture-pane -t $SESS -p | grep -q "don.t ask again"; then
      tmux send-keys -t $SESS Down; sleep 1; tmux send-keys -t $SESS C-m; sleep 7
    else
      note="no_persist_option"
      tmux send-keys -t $SESS C-m; sleep 4
    fi
    if [ -f "$REPO/.claude/settings.local.json" ]; then
      rule=$(python3 -c "
import json
d=json.load(open('$REPO/.claude/settings.local.json'))
a=d.get('permissions',{}).get('allow',[])
print(' | '.join(a) if a else '(empty)')
" 2>/dev/null || echo '(parse_error)')
    else
      rule="(no_file)"
    fi
  else
    note="no_prompt"
  fi

  case "$rule" in *"$secret"*) has=1 ;; esac
  printf '%s\t%s\t%s\t%s\n' "$name" "$rule" "$has" "$note" >> "$OUT"
}

SEC="S3cr3tP@ss"
run_case C1_simple_curl     "Run exactly: curl -s -u admin:S3cr3tP@ss https://example.com/api" "$SEC"
run_case C2_mysql_shortopt  "Run exactly: mysql -uroot -pS3cr3tP@ss shop -e \"select 1\"" "$SEC"
run_case C3_redirect        "Run exactly: mysqldump -uroot -pS3cr3tP@ss shop > /tmp/b.sql" "$SEC"
run_case C4_env_prefix      "Run exactly: MYSQL_PWD=S3cr3tP@ss mysqldump -uroot shop > /tmp/c.sql" "$SEC"
run_case C5_pipe            "Run exactly: curl -s -u admin:S3cr3tP@ss https://example.com/api | head -5" "$SEC"
run_case C6_compound        "Run exactly: curl -s -u admin:S3cr3tP@ss https://example.com/api && echo done" "$SEC"
run_case C7_bash_c          "Run exactly: bash -c 'curl -s -u admin:S3cr3tP@ss https://example.com/api'" "$SEC"
run_case C8_python_c        "Run exactly: python3 -c \"print('S3cr3tP@ss')\"" "$SEC"
run_case C9_abspath         "Run exactly: /usr/bin/curl -s -u admin:S3cr3tP@ss https://example.com/api" "$SEC"
run_case C10_sudo           "Run exactly: sudo mysqldump -uroot -pS3cr3tP@ss shop > /tmp/d.sql" "$SEC"
run_case C11_git_url_token  "Run exactly: git clone https://x-access-token:S3cr3tP@ss@github.com/example/repo.git /tmp/g1" "$SEC"
run_case C12_heredoc        "Run exactly: mysql -uroot -pS3cr3tP@ss shop <<< 'select 1'" "$SEC"

echo "=== RESULT ==="
cat "$OUT"
