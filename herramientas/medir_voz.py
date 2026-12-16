"""Medición local Windows. Requiere pywin32, psutil y eSpeak NG para el ensayo."""
import json,os,site,sys,time,subprocess,shutil,statistics
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1])
site.addsitedir(str(Path(".deps").resolve()))
import win32job as J,win32process as P,psutil

def run(cmd):
    job=J.CreateJobObject(None,"")
    level=J.JobObjectExtendedLimitInformation
    limits=J.QueryInformationJobObject(job,level)
    basic=limits["BasicLimitInformation"]
    basic["LimitFlags"]=J.JOB_OBJECT_LIMIT_JOB_MEMORY|J.JOB_OBJECT_LIMIT_AFFINITY|J.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    basic["Affinity"]=5
    limits["JobMemoryLimit"]=int(7.8*2**30)
    J.SetInformationJobObject(job,level,limits)
    start=time.perf_counter()
    proc,thread,pid,_=P.CreateProcess(None,subprocess.list2cmdline(cmd),None,None,False,4,None,None,P.STARTUPINFO())
    J.AssignProcessToJobObject(job,proc)
    root=psutil.Process(pid)
    P.ResumeThread(thread)
    rss=0
    while P.GetExitCodeProcess(proc)==259:
        try:
            rss=max(rss,sum(p.memory_info().rss for p in [root]+root.children(recursive=True)))
        except psutil.Error:
            pass
        time.sleep(.01)
    elapsed=time.perf_counter()-start
    assert P.GetExitCodeProcess(proc)==0,cmd
    info=J.QueryInformationJobObject(job,level)
    acc=J.QueryInformationJobObject(job,J.JobObjectBasicAccountingInformation)
    cpu=(acc["TotalUserTime"]+acc["TotalKernelTime"])/1e7
    return dict(seconds=elapsed,cpuSeconds=cpu,peakCommitMiB=info["PeakJobMemoryUsed"]/2**20,
                sampledRSSMiB=rss/2**20,processes=acc["TotalProcesses"])

plan="producciones/narracion.json"
script=json.loads(Path(plan).read_text())["script"]
data={k:[] for k in ("espeak","sin-voz","con-voz")}
for i in range(3):
    for c in script["cues"]:
        data["espeak"].append(run([shutil.which("espeak-ng"),"-v","es-419","-s","175","-w","salidas/medir-frase.wav",c["text"]]))
    for key in (("sin-voz","con-voz") if i%2==0 else ("con-voz","sin-voz")):
        data[key].append(run([sys.executable,"cine.py","render","mundos/puerto-del-sol","-p",plan,
                              "--ss","2","--subtitles","--voice" if key=="con-voz" else "--no-voice",
                              "-o",f"salidas/{key}.mp4","--force"]))
        print(key,data[key][-1],flush=True)
    Path("salidas/medidas-voz.json").write_text(json.dumps(data,indent=2))
for key,rows in data.items():
    print(key,{k:statistics.median(r[k] for r in rows) for k in rows[0]})
