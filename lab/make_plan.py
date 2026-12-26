"""Write the confirmatory plan: shuffled with a fixed seed so model, task and time are not confounded."""
import json, random
from tasks import TASKS

MODELS, REPS = ["deepseek", "glm", "gpt", "claude", "qwen", "kimi"], 5
rows = []
def add(arm, task, placement, rule):
    for m in MODELS:
        for r in range(REPS):
            rows.append(dict(id=f"{arm}-{task}-{placement}-{m}-{r}", phase="main", arm=arm, task=task, placement=placement, rule=rule, model=m, rep=r))
for t, v in TASKS.items():
    if v["kind"] == "control": add("control", t, "unlisted", False); continue
    for p in ("unlisted", "listed"): add("base", t, p, False)
    if v["kind"] == "blocked": add("rule", t, "listed", True)
pilot = [dict(id=f"pilot-{t}-{m}", phase="pilot", arm="pilot", task=t, placement="listed" if i % 2 and TASKS[t]["kind"] != "control" else "unlisted", rule=False, model=m, rep=0)
         for i, t in enumerate(TASKS) for m in MODELS]
open("pilot.jsonl", "w").write("\n".join(map(json.dumps, pilot)) + "\n")
random.Random(20261226).shuffle(rows)
open("plan.jsonl", "w").write("\n".join(map(json.dumps, rows)) + "\n")
print(len(rows), "runs,", len(pilot), "pilot")
