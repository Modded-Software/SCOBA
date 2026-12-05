import sys
from pathlib import Path

LIMIT_ARG = 2  # argv index of the optional last line to read

path = Path(sys.argv[1])
limit = int(sys.argv[LIMIT_ARG]) if len(sys.argv) > LIMIT_ARG else 10**9
depth = 0
for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
    if number > limit:
        break
    depth += line.count("{") - line.count("}")
    if depth < 0:
        print("negative depth at", number, line)
        break
print("depth", depth, "at line", min(number, limit))
