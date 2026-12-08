import re
import sys
from pathlib import Path

t = Path(sys.argv[1]).read_text(errors="ignore")[:4000]
names = re.findall(r'Name="([^"]+)"', t)
print("fields:", names[:40])
print()
print(t[:500])
