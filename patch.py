from pathlib import Path

p = Path("agent/planner.py")
s = p.read_text(encoding="utf-8")
old = "The last step should be synthesising the findings."
assert old in s, "planner text not found"
p.write_text(s.replace(old, old + "\nAt least one step must read a full web page with fetch_page instead of relying on search snippets.", 1), encoding="utf-8")

e = Path("agent/executor.py")
t = e.read_text(encoding="utf-8")
old2 = "Do not repeat a failed call unchanged."
assert old2 in t, "executor text not found"
e.write_text(t.replace(old2, old2 + "\n- Search snippets are short and can be wrong. For the key facts of a step, open the most relevant result with fetch_page before finishing, unless a page already failed to load.", 1), encoding="utf-8")
print("patched both files")