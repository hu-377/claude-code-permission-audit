import subprocess, sys
repo, needle = sys.argv[1], sys.argv[2]
def run(c): return subprocess.run(c, cwd=repo, shell=True, capture_output=True, text=True, errors="ignore").stdout
commits = run("git rev-list --all").split()
hit_commits = 0
for c in commits:
    if needle in run(f"git show {c}"):
        hit_commits += 1
objs = run("git cat-file --batch-all-objects --batch")
hit_objs = objs.count(needle)
print(f"reachable commits        : {len(commits)}")
print(f"commits containing secret: {hit_commits}")
print(f"objects containing secret: {hit_objs}")
