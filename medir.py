import os,sys,site,time,json,subprocess,statistics
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
site.addsitedir(str(Path('.deps').resolve()))
import win32job as J,win32process as P,win32api as A,win32con as C,psutil
def run():
 job=J.CreateJobObject(None,'')
 level=J.JobObjectExtendedLimitInformation
 d=J.QueryInformationJobObject(job,level)
 l=d['BasicLimitInformation']
 l['LimitFlags']=J.JOB_OBJECT_LIMIT_JOB_MEMORY|J.JOB_OBJECT_LIMIT_AFFINITY|J.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
 l['Affinity']=5
 d['JobMemoryLimit']=int(7.8*2**30)
 J.SetInformationJobObject(job,level,d)
 t=time.perf_counter()
 proc,th,pid,tid=P.CreateProcess(None,subprocess.list2cmdline([sys.executable,'puerto.py']),None,None,False,4,None,None,P.STARTUPINFO())
 J.AssignProcessToJobObject(job,proc)
 P.ResumeThread(th)
 root=psutil.Process(pid)
 rss=0
 while P.GetExitCodeProcess(proc)==259:
  try:rss=max(rss,sum(q.memory_info().rss for q in [root]+root.children(recursive=True)))
  except psutil.Error:pass
  time.sleep(.04)
 elapsed=time.perf_counter()-t
 assert P.GetExitCodeProcess(proc)==0
 info=J.QueryInformationJobObject(job,level)
 acc=J.QueryInformationJobObject(job,J.JobObjectBasicAccountingInformation)
 cpu=(acc['TotalUserTime']+acc['TotalKernelTime'])/1e7
 result=json.loads(Path('toma.json').read_text())
 result.update(total_s=elapsed,peak_commit_MiB=info['PeakJobMemoryUsed']/2**20,peak_rss_sum_MiB=rss/2**20,cpu_seconds=cpu,cpu_percent_2=100*cpu/(elapsed*2),processes=acc['TotalProcesses'],limit_GiB=info['JobMemoryLimit']/2**30)
 print(result,flush=True)
 return result
runs=[]
for i in range(3):
 runs.append(run())
 Path('mediciones.json').write_text(json.dumps(runs,indent=2))


