from pathlib import Path
p = Path("app/generation/prompt.py")
s = p.read_text(encoding="utf-8")
old = r'''blocks.append(f"{header}:\n{c['text']}")'''
new = r'''text = c["text"].replace("<passages>", "").replace("</passages>", "")
        blocks.append(f"{header}:\n{text}")'''
assert old in s, "pattern not found"
p.write_text(s.replace(old, new), encoding="utf-8")
print("patched")
