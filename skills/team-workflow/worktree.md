# 外部智能体写文件：临时工作树

外部智能体不直接改用户的工作区。以下命令在仓库根目录执行，需要 bash（Git Bash 可以，纯 sh 不行）。
每个代码块各用一次独立的 shell 调用运行（很多智能体的 shell 工具每次都是新进程，变量不保留）；第 1 节开了 `set -euo pipefail`，
不要在会延续到后续命令的持久会话里执行它。
前提：当前目录是 git 仓库，并且已有提交（`git rev-parse --verify HEAD` 成功）。不满足时不改派外部智能体写代码，告诉用户原因。

临时目录的变量叫 `WT_ROOT`，不要用 `TMP`：`TMP` 是 Windows 的临时目录环境变量，覆盖它会影响同一 shell 里的其他命令。
临时目录名都带 `team-workflow.` 前缀，这样 git 自己的工作树登记里就能认出本流程留下的树。

## 0. 先查上次的残留

进程中断或漏了第 4 节时，工作树会留在 git 的登记里。建树前先查：

```bash
git worktree prune
git worktree list --porcelain | grep '^worktree .*/team-workflow\.[^/]*/wt$' || echo "没有残留"
```

列出了路径时，把它告诉用户：不是当前任务建的，问过用户再按第 4 节清理，不要自己接着用。
清理前先在同一次 shell 调用里设好变量：`REPO=$(git rev-parse --show-toplevel)`，`WT_ROOT` 取列出的路径去掉末尾的 `/wt`。
只查得到当前仓库的；其他仓库的残留要到那个仓库里查。

## 1. 建树并带上未提交的改动

先看有哪些未跟踪文件要带进去。下面脚本会跳过疑似密钥文件：把完整路径转成小写后按规则匹配，跳过的文件会逐个打印出来。
规则没覆盖到的敏感文件，先告诉用户。用户决定不带时，把它的路径（小写）加进 `case` 规则再运行。

```bash
git ls-files --others --exclude-standard
```

```bash
set -euo pipefail
REPO=$(git rev-parse --show-toplevel)
WT_ROOT=$(mktemp -d -t team-workflow.XXXXXX)
echo "REPO=$REPO WT_ROOT=$WT_ROOT"

# 后面任一步失败时自动清理，不留下登记过的工作树和临时目录
clean_up_after_failure() {
  echo "建树失败，正在清理 $WT_ROOT"
  git -C "$REPO" worktree remove --force "$WT_ROOT/wt" 2>/dev/null || true
  git -C "$REPO" worktree prune
  rm -rf "$WT_ROOT"
}
trap clean_up_after_failure ERR

git -C "$REPO" worktree add --detach "$WT_ROOT/wt" HEAD
git -C "$REPO" diff HEAD --binary > "$WT_ROOT/uncommitted.patch"
if [ -s "$WT_ROOT/uncommitted.patch" ]; then
  git -C "$WT_ROOT/wt" apply --index "$WT_ROOT/uncommitted.patch"
fi
git -C "$REPO" ls-files --others --exclude-standard -z |
  while IFS= read -r -d '' f; do
    lower_path=$(printf '%s' "$f" | tr '[:upper:]' '[:lower:]')
    case "$lower_path" in
      .env | .env.* | */.env | */.env.* | \
      *.pem | *.key | *.p12 | *.pfx | \
      *id_rsa* | *id_ed25519* | .ssh/* | */.ssh/* | \
      *secret* | *credential*)
        echo "跳过疑似密钥文件：$f"
        continue
        ;;
    esac
    mkdir -p "$WT_ROOT/wt/$(dirname "$f")"
    cp "$REPO/$f" "$WT_ROOT/wt/$f"
  done
git -C "$WT_ROOT/wt" add -A
BASE_TREE=$(git -C "$WT_ROOT/wt" write-tree)
trap - ERR
echo "REPO=$REPO WT_ROOT=$WT_ROOT BASE_TREE=$BASE_TREE"
```

shell 的变量不跨调用保留，把最后一行输出的 `REPO`、`WT_ROOT` 和 `BASE_TREE` 记下来，后面写实际值。
脚本中途报错会自动清理后停下；把报错告诉用户，不要在半成品的树上继续。

如果有正常文件被误跳过（例如源码名里带 `secret`），在汇报里说明，并在**运行智能体之前**补进去、重建基线，
否则它会被当成智能体的新增文件进补丁，导致整个补丁应用失败：

```bash
mkdir -p "$WT_ROOT/wt/$(dirname "<文件>")" && cp "$REPO/<文件>" "$WT_ROOT/wt/<文件>"
git -C "$WT_ROOT/wt" add -A && git -C "$WT_ROOT/wt" write-tree   # 输出就是新的 BASE_TREE，替换原来记下的值
```

## 2. 在 `$WT_ROOT/wt` 里运行智能体卡的写命令

## 3. 取回改动

```bash
git -C "$WT_ROOT/wt" add -A
git -C "$WT_ROOT/wt" diff --cached --binary "$BASE_TREE" > "$WT_ROOT/result.patch"
git -C "$WT_ROOT/wt" diff --cached --stat "$BASE_TREE"
```

检查改动的文件都在任务范围内，再应用。补丁为空表示智能体没有改任何文件：这不是冲突，跳过应用，
如实告诉用户它没有产出改动（`git apply` 遇到空补丁会报 `No valid patches in input`，不要当成应用失败）。

```bash
if [ ! -s "$WT_ROOT/result.patch" ]; then
  echo "补丁为空：智能体没有改动文件，跳过应用"
else
  git -C "$REPO" apply --check "$WT_ROOT/result.patch" && git -C "$REPO" apply "$WT_ROOT/result.patch"
fi
```

应用不上就告诉用户冲突在哪，不用 `--reject`、不强行覆盖。应用后照常验证和审查。

## 4. 清理

不论成功、应用失败，还是用户放弃，都要清理（漏了的，下次开工由第 0 节查出来）：

```bash
git -C "$REPO" worktree remove --force "$WT_ROOT/wt"
git -C "$REPO" worktree prune
rm -rf "$WT_ROOT"
```

工作树不是沙箱：智能体写到树外的内容发现不了。改派外部智能体写代码前告诉用户这一点。
