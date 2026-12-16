import argparse
from collections import Counter
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import subprocess
import tempfile
import time
import zipfile
from . import review, events, perception, materials, controls, particles, behaviors, recipes, narration, montage, sets, studio, storyboard, draft, presentation, audio, library, tools
from .actions import COMMANDS, arguments, author
from .scene import Scene, read, require, MATERIALS, EASING


def parser():
    p = argparse.ArgumentParser(description="Motor 0.13.2 · Plan Agente Libre · Mundo y producción se especifican por separado.")
    subs = p.add_subparsers(dest="cmd",required=True)
    commands = dict(doctor="Dependencias y versión",inspect="Resumen del catálogo",query="Buscar por ID, tipo o distancia",
                    new="Crear un plan independiente",check="Validar la línea temporal",preview="Fotograma PNG",
                    render="Exportar MP4",view="Visor interactivo local",pack="Guardar base y plan en un ZIP")
    commands.update(COMMANDS)
    commands.update(review.TOOLS)
    commands["see"]="Inventario por encuadre, recorte y oclusión"
    commands.update(events.COMMANDS)
    commands.update(materials.COMMANDS)
    commands.update(controls.COMMANDS)
    commands.update(particles.COMMANDS)
    commands.update(behaviors.COMMANDS)
    commands.update(recipes.COMMANDS)
    commands.update(narration.COMMANDS)
    commands.update(montage.COMMANDS)
    commands.update(sets.COMMANDS)
    commands.update(studio.COMMANDS)
    commands.update(storyboard.COMMANDS)
    commands.update(draft.COMMANDS)
    commands.update(presentation.OVERLAY_COMMANDS)
    commands.update(audio.COMMANDS)
    commands.update(library.COMMANDS)
    for name,help_text in commands.items():
        c = subs.add_parser(name,help=help_text)
        if name=="doctor":
            c.add_argument("--profile",action="store_true",help="Mostrar perfil de recursos y afinidad")
            continue
        if name=="recipes":
            recipes.arguments(c,name)
            continue
        c.add_argument("world",type=Path)
        if name=="inspect":
            c.add_argument("--capabilities",action="store_true",help="Mapa de tareas a comandos")
        if name=="new":
            c.add_argument("--profile",choices=["shorts","landscape"],default="shorts")
            c.add_argument("-p","--plan",type=Path,help="Adaptar un plan existente a una copia")
        else:
            c.add_argument("-p","--plan",type=Path,required=name in COMMANDS or (name in controls.COMMANDS and name!="sample") or name in ("fix","event","save-event","remove-event","material","emit","rule","apply-recipe","save-recipe","script","track","blocks","retime","set","brief","status","apply","history","undo","diff","storyboard","draft","overlay","transition","audio","apply-template"))
        if name in sets.COMMANDS:
            sets.arguments(c,name)
        if name in studio.COMMANDS:
            studio.arguments(c,name)
        if name in storyboard.COMMANDS:
            storyboard.arguments(c,name)
        if name in draft.COMMANDS:
            draft.arguments(c,name)
        if name in presentation.OVERLAY_COMMANDS:
            presentation.arguments(c,name)
        if name in audio.COMMANDS:
            audio.arguments(c,name)
        if name in library.COMMANDS:
            library.arguments(c,name)
        if name in montage.COMMANDS:
            montage.arguments(c,name)
        if name in narration.COMMANDS:
            narration.arguments(c,name)
        if name in recipes.COMMANDS:
            recipes.arguments(c,name)
        if name in behaviors.COMMANDS:
            behaviors.arguments(c,name)
        if name in particles.COMMANDS:
            particles.arguments(c,name)
        if name in controls.COMMANDS:
            controls.arguments(c,name)
        if name in materials.COMMANDS:
            materials.arguments(c,name)
        if name in events.COMMANDS:
            events.arguments(c,name)
        if name=="see":
            perception.options(c)
        if name in review.TOOLS:
            review.options(c,name)
        if name in COMMANDS:
            arguments(c,name)
        if name in ("new","preview","render","pack"):
            c.add_argument("-o","--output",required=True,type=Path)
            c.add_argument("--force",action="store_true")
        if name in ("inspect","query","see","audit","fix","compare","status","emitters","library"):
            c.add_argument("--brief",action="store_true",help="Salida compacta para agentes")
            c.add_argument("--fields",help="Lista separada por comas de campos a conservar")
        if name in ("query","preview","view"):
            c.add_argument("-f","--frame",type=str,default=0)
        if name in ("preview","render","view"):
            c.add_argument("--size",help="Ancho x alto, por ejemplo 1080x1920")
        if name=="check":
            c.add_argument("--obstacles",nargs="+",default=[],metavar="TIPO")
            c.add_argument("--aspect",help="Por defecto se usa el aspecto del plan")
        if name=="render":
            c.add_argument("--voice",action=argparse.BooleanOptionalAction,default=False,help="Incluir guía de voz local")
            c.add_argument("--subtitles",action=argparse.BooleanOptionalAction,default=False,help="Incrustar subtítulos")
            c.add_argument("--ss",type=int,choices=[1,2],default=1)
            c.add_argument("--reuse",action="store_true",help="Reutilizar segmentos de planos ya renderizados")
            c.add_argument("--resume",action="store_true",help="Reanudar renderizando solo los segmentos que faltan")
            c.add_argument("--formats",help="Aspectos separados por comas, por ejemplo 9:16,16:9,1:1")
        if name=="query":
            c.add_argument("--kind")
            c.add_argument("--tag")
            c.add_argument("--id")
            c.add_argument("--near",metavar="ID")
            c.add_argument("--limit",type=int,default=5)
            c.add_argument("--tallest",action="store_true")
            c.add_argument("--visible-only",action="store_true",help="Filtra ocultos, sin probar oclusión")
    return p


def query(scene,a):
    state = scene.state(a.frame)
    ids = list(scene.items)
    if a.id:
        require(a.id in state,f"ID desconocido: {a.id}")
        ids = [a.id]
    if a.kind:
        ids = [i for i in ids if scene.items[i]["kind"]==a.kind]
    if a.tag:
        ids=[i for i in ids if a.tag in scene.items[i].get("tags",[])]
    if a.visible_only:
        ids = [i for i in ids if state[i]["visible"]]
    if a.near:
        require(not a.tallest and a.near in state,"Referencia inexistente o dos ordenaciones")
        for i in ids:
            state[i]["distance"] = math.dist(state[i]["pos"],state[a.near]["pos"])
        ids = sorted((i for i in ids if i!=a.near),key=lambda i:state[i]["distance"])
    if a.tallest:
        ids.sort(key=lambda i:-state[i]["height"])
    require(a.limit>0,"Se requiere un límite positivo")
    rows=[]
    for i in ids[:a.limit]:
        row=dict({k:v for k,v in scene.items[i].items() if k not in ("pos","joints")},**state[i],id=i)
        if scene.entity_sets.get(i) is not None:
            row["set"]=scene.entity_sets[i]
        rows.append(row)
    return dict(frame=a.frame,environment=scene.effects.environment(a.frame),total=len(ids),results=rows)


def run(a):
    if a.cmd=="doctor":
        result=dict(version="0.13.2",python=sys.version.split()[0],glb=importlib.util.find_spec("gltf") is not None,panda3d=importlib.util.find_spec("panda3d") is not None,
                    espeakNG=tools.find("espeak-ng"),ffmpeg=tools.find("ffmpeg"),ffprobe=tools.find("ffprobe"))
        if getattr(a,"profile",False):
            affinity=None
            try:
                if hasattr(os,"sched_getaffinity"):
                    affinity=len(os.sched_getaffinity(0))
                elif os.name=="nt":
                    import ctypes
                    proc=ctypes.c_ulong(); system=ctypes.c_ulong()
                    if ctypes.windll.kernel32.GetProcessAffinityMask(ctypes.windll.kernel32.GetCurrentProcess(),
                                                                   ctypes.byref(proc),ctypes.byref(system)):
                        affinity=bin(proc.value).count("1")
            except Exception:
                affinity=None
            result["profile"]=dict(cpuLogical=os.cpu_count(),cpuAffinity=affinity,targetLogicalCPUs=2,gpuRequired=False,
                                   targetRamGiB=7.8,renderer="Panda3D + TinyDisplay (CPU)",note="El motor no reserva RAM; la cuota pertenece al entorno anfitrión.")
        return result
    if a.cmd=="recipes":
        return recipes.catalog(a)
    plan = getattr(a,"plan",None)
    create=a.cmd=="event" and not plan.exists()
    scene = Scene(a.world,read(plan) if plan and not create else None,plan.resolve().parent if plan else None)
    if getattr(a,"frame",None) is not None:
        a.frame=controls.when(scene,a.frame)
    if a.cmd=="new":
        if plan:
            require(plan.resolve()!=a.output.resolve(),"Guarda la adaptación en otro archivo")
            require(not scene.models or plan.resolve().parent==a.output.resolve().parent,
                    "Guarda la copia junto al plan para compartir los GLB")
        scene.plan["profile"]=a.profile
        scene=Scene(a.world,scene.plan,a.output.resolve().parent)
    if hasattr(a,"aspect") and a.aspect is None:
        a.aspect=scene.aspect
    if a.cmd in narration.COMMANDS or a.cmd in montage.COMMANDS:
        from .resources import limit_cpu
        limit_cpu()
        return montage.run(scene,a) if a.cmd in montage.COMMANDS else narration.run(scene,a)
    if a.cmd in sets.COMMANDS:
        return sets.run(scene,a)
    if a.cmd in studio.COMMANDS:
        return studio.run(scene,a)
    if a.cmd in storyboard.COMMANDS:
        return storyboard.run(scene,a)
    if a.cmd in draft.COMMANDS:
        return draft.run(scene,a)
    if a.cmd in presentation.OVERLAY_COMMANDS:
        return presentation.run(scene,a)
    if a.cmd in audio.COMMANDS:
        return audio.run(scene,a)
    if a.cmd in library.COMMANDS:
        return library.run(scene,a)
    if a.cmd in recipes.COMMANDS:
        return recipes.run(scene,a)
    if a.cmd in behaviors.COMMANDS:
        return behaviors.run(scene,a)
    if a.cmd in particles.COMMANDS:
        return particles.run(scene,a)
    if a.cmd in controls.COMMANDS:
        return controls.run(scene,a)
    if a.cmd in materials.COMMANDS:
        return materials.run(scene,a)
    if a.cmd in events.COMMANDS:
        return events.run(scene,a)
    if a.cmd=="see":
        return perception.run(scene,a)
    if a.cmd in review.TOOLS:
        return review.run(scene,a)
    if a.cmd in COMMANDS:
        return author(a,scene)
    if a.cmd=="inspect":
        if getattr(a,"capabilities",False):
            return dict(capabilities={
                "planificar":["brief","status","blocks","retime"],
                "crear":["new","import","create vía JSON","set","material","edit","clone","delete"],
                "dirigir":["shot","apply-template","camera","ensure en shot"],
                "animar":["edit --clip/--key","rule","event","emit","env","light"],
                "observar":["storyboard","preview","see","audit","compare","fix"],
                "presentar":["overlay","transition","audio","script","track"],
                "reutilizar":["library","recipes","save-recipe","apply-recipe","set --file"],
                "iterar":["apply","history","undo","diff","render --reuse/--resume/--formats"],
                "compartir":["pack","render"]}, guides=["GUIA-AGENTE.md","PLAN-AGENTE-LIBRE.md","FORMATO.md"])
        return dict(profile=scene.profile,aspect=scene.aspect,size=scene.size,name=scene.world["name"],base=scene.hash,coordinates="m / +Z",fps=scene.fps,
                    frames=scene.frames,cues=scene.cue_times,narrationGuide="NARRACION.md",montageGuide="MONTAJE.md",setsGuide="CONJUNTOS.md",palGuide="GUIA-AGENTE.md",
                    sets={name:dict(entities=len(spec["entities"]),environment=sorted(spec.get("environment",{}))) for name,spec in scene.sets.items()},
                    events=events.summary(scene),shots=len(scene.shots),entities=len(scene.items),
                    rules=list(scene.behaviors.log),rulesGuide="REGLAS.md",recipesGuide="BIBLIOTECA.md",recipesCommand="python cine.py recipes",
                    emitters=list(scene.particles.emitters),particleBudget=scene.particles.budget,particleGuide="PARTICULAS.md",
                    markers=scene.plan.get("markers",{}),lights=list(scene.plan.get("lights",{})),presets=list(controls.PRESETS),controls="CONTROLES.md",
                    editing=dict(select=["--id","--kind","--tag"],materials=list(MATERIALS)+sorted(scene.materials),materialGuide="MATERIALES.md",ease=list(EASING),
                                 guide="EDICION.md",preview="edit --dry-run"),
                    tags=Counter(tag for e in scene.items.values() for tag in e.get("tags",[])),
                    supports=[i for i,e in scene.items.items() if "surfaceZ" in e or "box" in e],
                    kinds=Counter(e["kind"] for e in scene.items.values()),landmarks=scene.world.get("landmarks",[]))
    if a.cmd=="query":
        return query(scene,a)
    if a.cmd=="check":
        from .quality import check
        w,h=map(float,a.aspect.split(":"))
        require(w>0 and h>0 and math.isfinite(w/h),"Aspecto positivo requerido")
        return check(scene,a.obstacles,w/h)
    if a.cmd in ("preview","render","view"):
        from .resources import limit_cpu
        cpus = limit_cpu()
        w,h=scene.size
        if a.size:
            w,h=map(int,a.size.lower().split("x"))
        elif a.cmd=="preview" or (a.cmd=="view" and h>w):
            w,h=w//2,h//2
        require(all(16<=v<=4096 and not v%2 for v in (w,h)),"Dimensiones pares de 16 a 4096")
        if a.cmd=="view":
            from .render import Renderer
            Renderer(scene,w,h,True).view(a.frame)
            return dict(closed=True)
    out = a.output.resolve()
    suffix = dict(new=".json",preview=".png",render=".mp4",pack=".zip")[a.cmd]
    formats=getattr(a,"formats",None) if a.cmd=="render" else None
    require(out.suffix.lower()==suffix,f"Usa la extensión {suffix}")
    require(not out.is_relative_to(scene.root),"Escribe fuera del mundo base")
    require(formats or not out.exists() or a.force,"Salida existente. Usa otro nombre o --force")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        path = Path(tmp)/out.name
        result = dict(output=str(out),base=scene.hash)
        if a.cmd=="new":
            result.update(profile=scene.profile,aspect=scene.aspect,size=scene.size)
            path.write_text(json.dumps(scene.plan,indent=2,ensure_ascii=False),encoding="utf8")
        elif a.cmd=="pack":
            with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
                for name in scene.files:
                    z.write(scene.root/name,"world/"+name)
                for digest,asset in scene.models.items():
                    z.write(asset,"assets/"+digest+".glb")
                audio_spec=scene.plan.get("audio") or {}
                for track in [*audio_spec.get("music",[]),*audio_spec.get("sfx",[])]:
                    rel=track["file"]
                    z.write((scene.directory/rel).resolve(),rel)
                for cue in scene.plan.get("script",{}).get("cues",[]):
                    if cue.get("audio"):
                        rel=cue["audio"]
                        z.write((scene.directory/rel).resolve(),rel)
                z.writestr("plan.json",json.dumps(scene.plan,indent=2))
                z.writestr("LEEME.txt","Motor 0.13.2 requerido. Extraer y ejecutar python cine.py check world -p plan.json")
        else:
            from .render import export
            ss = getattr(a,"ss",1)
            require(max(w,h)*ss <= 4096,"Resolución interna excesiva")
            result["cpus"] = cpus
            voice=getattr(a,"voice",False)
            subs=getattr(a,"subtitles",False)
            started=time.perf_counter()
            if voice or subs:
                require("script" in scene.plan,"Añade un guion con script --file")
            if voice:
                result["speech"]=narration.guide(scene,Path(tmp)/"guide.wav")
            reuse=getattr(a,"reuse",False)
            resume=getattr(a,"resume",False)
            if formats:
                aspects=[item.strip() for item in formats.split(",") if item.strip()]
                require(1<=len(aspects)<=4,"Usa de 1 a 4 formatos separados por comas")
                base_w,base_h=(map(int,a.size.lower().split("x")) if a.size else scene.size)
                long_side=base_w if a.size else 1280
                long_side=long_side//2*2
                specs=[]
                for aspect in aspects:
                    try:
                        aw,ah=map(int,aspect.split(":"))
                    except ValueError:
                        raise ValueError(f"Aspecto inválido: {aspect}. Usa por ejemplo 9:16")
                    require(aw>0 and ah>0,"Aspecto positivo requerido")
                    g=math.gcd(aw,ah); aw//=g; ah//=g
                    if aw>=ah:
                        fw=long_side; fh=max(16,round(long_side*ah/aw/2)*2)
                    else:
                        fh=long_side; fw=max(16,round(long_side*aw/ah/2)*2)
                    require(16<=fw<=4096 and 16<=fh<=4096 and max(fw,fh)*ss<=4096,"Resolución de formato inválida")
                    out_fmt=out.with_name(f"{out.stem}-{aw}x{ah}{out.suffix}").resolve()
                    require(not out_fmt.is_relative_to(scene.root),"Escribe fuera del mundo base")
                    require(a.force or not out_fmt.exists(),f"Salida existente: {out_fmt.name}. Usa otro nombre o --force")
                    specs.append((f"{aw}:{ah}",(fw,fh),out_fmt))
                require(len({s[2] for s in specs})==len(specs),"Formatos repetidos")
                exports=[]
                for aspect,(fw,fh),out_fmt in specs:
                    temp_path=Path(tmp)/f"{out_fmt.stem}.mp4"
                    data=export(scene,temp_path,(fw,fh),None,ss,voice,subs,reuse=reuse,resume=resume)
                    exports.append((temp_path,out_fmt,aspect,(fw,fh),data))
                for temp_path,out_fmt,aspect,size_fmt,data in exports:
                    os.replace(temp_path,out_fmt)
                result.pop("output",None)
                result.update(outputs=[str(item[1]) for item in exports],
                              formats=[dict(aspect=item[2],size=list(item[3]),output=str(item[1]),
                                            **{k:v for k,v in item[4].items() if k!="output"}) for item in exports])
                if voice or subs:
                    result["totalSeconds"]=round(time.perf_counter()-started,3)
                return result
            if subs:
                (Path(tmp)/"captions.ass").write_text(narration.captions(scene,True,(w,h)),encoding="utf8")
            if a.cmd=="render":
                result.update(voice=voice,subtitles=subs)
            result.update(export(scene,path,(w,h),getattr(a,"frame",None),ss,voice,subs,reuse=reuse,resume=resume))
            if voice or subs:
                result["totalSeconds"]=round(time.perf_counter()-started,3)
            result["output"] = str(out)
        os.replace(path,out)
    return result


def _field_list(text):
    fields=[item.strip() for item in str(text).split(",") if item.strip()]
    require(fields,"--fields requiere al menos un campo")
    return fields


def project_output(a,result):
    """Aplica --brief y --fields sin cambiar el cálculo interno de los comandos."""
    cmd=a.cmd
    fields=getattr(a,"fields",None)
    brief=bool(getattr(a,"brief",False))
    if cmd=="query":
        if brief and not fields:
            keep={"id","kind","pos","visible","set"}
        elif fields:
            keep=None
        else:
            return result
        rows=result.get("results",[])
        if fields:
            names=_field_list(fields)
            available={key for row in rows for key in row}
            unknown=set(names)-available
            require(not unknown,f"--fields desconoce en query: {sorted(unknown)}. Disponibles: {sorted(available)}")
            rows=[{key:row[key] for key in names if key in row} for row in rows]
        else:
            rows=[{key:row[key] for key in keep if key in row} for row in rows]
        out={key:result[key] for key in ("frame","total","results") if key in result}
        out["results"]=rows
        return out
    if cmd=="see":
        if not brief and not fields:
            return result
        names=_field_list(fields) if fields else ["id","kind","pixels","visible","status","blockers","cropped","occluded"]
        rows=result.get("objects",[])
        if rows:
            available={key for row in rows for key in row}
            unknown=set(names)-available
            require(not unknown,f"--fields desconoce en see: {sorted(unknown)}. Disponibles: {sorted(available)}")
        if "objects" in result:
            result=dict(result)
            result["objects"]=[{key:row[key] for key in names if key in row} for row in rows]
        if brief:
            keep=("frame","maskSize","counts","maskMode","particlesIncluded","warning","translucent","objects")
            result={key:result[key] for key in keep if key in result}
        return result
    if cmd=="inspect" and brief:
        result=dict(result)
        keep=("name","base","profile","aspect","size","fps","frames","shots","entities","sets","kinds","brief","palGuide")
        result={key:result[key] for key in keep if key in result}
    if cmd in ("audit","fix","compare") and brief:
        top=("status","changed","remaining","activePlan","output","video","maskMode","particlesIncluded","scope",
             "creativeReview","unmeasured","briefCoverage","defaultsUsed","report")
        out={key:result[key] for key in top if key in result}
        shots=[]
        for shot in result.get("shots",[]):
            item={key:shot[key] for key in ("shot","id","before","after","selected","reason","action") if key in shot}
            for part in ("before","after"):
                if part in item:
                    item[part]={key:item[part][key] for key in ("score","failedFrames","minVisibility","minScreenArea",
                                                               "issues","ensure","occluders","intervals") if key in item[part]}
            if "selected" in item:
                item["selected"]={key:item["selected"][key] for key in ("target","auto","lens","set","ensure") if key in item["selected"]}
            shots.append(item)
        if "shots" in result:
            out["shots"]=shots
        result=out
    if cmd=="emitters" and brief:
        result={key:result[key] for key in ("frame","active","budget","dropped","library","presets") if key in result}
    if cmd=="library" and brief:
        result=dict(result)
        if "results" in result:
            result["results"]=[{key:item[key] for key in ("kind","name","path","animations","skins","morphs","clips","dimensions","tags","collision","style","description") if key in item}
                               for item in result["results"]]
    if fields:
        names=_field_list(fields)
        unknown=set(names)-set(result.keys())
        require(not unknown,f"--fields desconoce en {cmd}: {sorted(unknown)}. Disponibles: {sorted(result.keys())}")
        result={key:result[key] for key in names if key in result}
    return result


def hint_for(message):
    rules=[
        ("ID desconocido","Consulta inspect, query o set; crea la entidad con import, clone o --set"),
        ("El ID ya existe","Elige otro ID o usa clone/edit sobre el existente"),
        ("Campo de producción desconocido","Revisa FORMATO.md; el plan admite format, base, frames, shots, changes, create, environment, events, profile, materials, lights, markers, emitters, particleBudget, rules, script, sets, brief, overlays, transitions, audio"),
        ("Salida existente","Usa otro nombre o añade --force"),
        ("Base diferente de la usada","Abre el mundo cuyo hash coincide con base; consulta inspect"),
        ("El conjunto ya existe","Usa --replace o set NOMBRE --remove"),
        ("Conjunto desconocido","Crea el conjunto con set o import --set; consulta inspect"),
        ("clip desconocido","Consulta el catálogo model.clips del GLB o query --id ID"),
        ("Máximo 64 conjuntos","Reutiliza un conjunto existente con set --replace"),
        ("No hay revisiones guardadas","Aplica un lote con apply para crear la primera revisión"),
        ("El lote requiere ops","Escribe {\"ops\":[{\"op\":\"edit\",...}]} o consulta PLAN-AGENTE-LIBRE.md"),
        ("Guardar el plan fuera del mundo","Escribe el plan en producciones/ o fuera de mundos/"),
        ("Usa --dry-run","Revisa la ayuda del comando con python cine.py COMANDO --help"),
    ]
    text=str(message)
    for needle,hint in rules:
        if needle.lower() in text.lower():
            return hint
    return None


def main():
    try:
        args=parser().parse_args()
        result = project_output(args,run(args))
        print(json.dumps(dict(ok=True,**result),ensure_ascii=True))
        return 0
    except (RecursionError,OverflowError,ZeroDivisionError,subprocess.SubprocessError,OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,AssertionError,RuntimeError,ImportError,EOFError) as exc:
        payload=dict(ok=False,error=type(exc).__name__,detail=str(exc))
        hint=hint_for(exc)
        if hint:
            payload["hint"]=hint
        print(json.dumps(payload,ensure_ascii=True))
        return 1
