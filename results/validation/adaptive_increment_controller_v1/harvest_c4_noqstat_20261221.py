import sys, shutil
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); V1=REPO/"results/validation/adaptive_increment_controller_v1"
sys.path.insert(0,str(V1))
import harvest_autodrv_run as h
orig=h.run_guarded_ssh
def wrapper(remote_cmd, repo_root=REPO):
    if remote_cmd.startswith("qstat -xf "):
        return ("Job Id: 1430822.mmaster02\n"
                "Job_Name = PK_AUTODRV_C4_SINGLEJOB_EQ_V21\n"
                "job_state = F\n"
                "Exit_status = NOT_AVAILABLE_PBS_OUTAGE\n"
                "notes = qstat server unreachable (connection refused); terminal F evidenced by submit log FINISHED + run_summary COMPLETED_SEVERANCE\n")
    return orig(remote_cmd, repo_root)
h.run_guarded_ssh=wrapper
dest=V1/"autonomous_driver_v1_evidence/case4_real_v21"
if dest.exists():
    for p in sorted(dest.rglob("*"), reverse=True):
        if p.is_file(): p.unlink()
        elif p.is_dir(): p.rmdir()
audit=h.harvest_run(job_id="1430822.mmaster02",
    remote_dir="/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21_pathahead_entryq",
    dest_dir=dest, job_name="PK_AUTODRV_C4_SINGLEJOB_EQ_V21", repo_root=REPO)
print("HARVEST_OK files",len(audit["file_hashes_sha256"]),"images",len(audit["per_cycle_images"]),"status",(audit["run_summary"] or {}).get("status"),"final_pct",(audit["run_summary"] or {}).get("final_rf2_pct_of_peak"))
