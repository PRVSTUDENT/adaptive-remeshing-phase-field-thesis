import glob, hashlib, json, os, re, shutil

arc = r"C:\Users\pruth\OpenClawPAD\ChatGPTBridge\archive"
files = sorted(glob.glob(arc + "/*HND-C22R-ORCH-20261215-001*"), key=os.path.getmtime)
print("archive:", [os.path.basename(f) for f in files])
if not files:
    print("NO ARCHIVE FILES")
    raise SystemExit(1)
resp_file = [f for f in files if "response" in os.path.basename(f)][0]
req_file = [f for f in files if "request" in os.path.basename(f)][0]
raw = open(resp_file, "rb").read()
txt = None
for enc in ("utf-8-sig", "utf-16", "utf-8"):
    try:
        txt = raw.decode(enc)
        print("decoded", enc)
        break
    except Exception:
        continue
inner = None
try:
    d = json.loads(txt)
    if isinstance(d, dict) and isinstance(d.get("response"), str):
        print("outer:", d.get("bridge_handoff_id"), d.get("status"), d.get("copied_at"))
        m = re.search(r"```json\s*(.*?)```", d["response"], re.S)
        inner = json.loads(m.group(1) if m else d["response"])
    else:
        inner = d
except Exception as e:
    print("json parse failed:", e)
    m = re.search(r"```json\s*(.*?)```", txt, re.S)
    if m:
        inner = json.loads(m.group(1))
    else:
        s = txt.index("{"); depth = 0
        for i in range(s, len(txt)):
            depth += {"{": 1, "}": -1}.get(txt[i], 0)
            if depth == 0:
                inner = json.loads(txt[s:i+1]); break
if not inner:
    print("NO INNER REVIEW PARSED")
    raise SystemExit(1)
for k in ["protocol", "correlation_id", "task_id", "goal_id", "iteration", "reviewed_commit", "decision", "action", "master_goal_status"]:
    print(k, "=", inner.get(k))
print("--- review_summary ---")
print(str(inner.get("review_summary"))[:1500])
print("--- next_instruction_to_antigravity ---")
print(str(inner.get("next_instruction_to_antigravity"))[:5000])
print("--- next_operation ---")
print(json.dumps(inner.get("next_operation"), indent=1)[:3000])
print("--- execution_authorization ---")
print(json.dumps(inner.get("execution_authorization"), indent=1)[:2500])
dst = r"D:\Master thesis\Adaptive remeshing\project_coordination\bridge_thesis_review\HND-C22R-ORCH-20261215-001.validated-response.json"
shutil.copy2(resp_file, dst)
print("archived SHA:", hashlib.sha256(open(dst, "rb").read()).hexdigest().upper())
dst2 = r"D:\Master thesis\Adaptive remeshing\project_coordination\bridge_thesis_review\HND-C22R-ORCH-20261215-001.request.txt"
shutil.copy2(req_file, dst2)
print("request SHA:", hashlib.sha256(open(dst2, "rb").read()).hexdigest().upper())
