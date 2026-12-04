"""Append Day 6 settings once, preserving the user's existing settings."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=root/'config/settings.py'
marker='# Day 6 authentication.'
old=p.read_text(encoding='utf-8')
if marker in old:
    print('Day 6 settings already present; unchanged.')
else:
    addition=(root/'scripts/day6_settings.txt').read_text(encoding='utf-8')
    compile(old+'\n\n'+addition,str(p),'exec')
    p.write_text(old.rstrip()+'\n\n'+addition,encoding='utf-8')
    print('Day 6 settings appended. Review git diff before migrations.')
