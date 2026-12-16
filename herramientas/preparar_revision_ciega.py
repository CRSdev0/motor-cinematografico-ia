"""Empaqueta entregas de ensayos PAL en una carpeta anónima para revisión humana ciega.

Uso:
  python herramientas/preparar_revision_ciega.py <carpeta_con_trial-a,b,c> <salida>

No modifica los ensayos. La clave que relaciona etiquetas con políticas queda fuera
de la carpeta que se entrega al revisor.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
BRIEFS={
 "a":"Explicar visualmente cómo circula el agua por el interior de una cañería (vertical, 8 s).",
 "b":"Presentar la Torre del Reloj de Puerto del Sol como pieza protagonista (vertical, 8 s).",
 "c":"Mostrar la fuente y un coche con partículas y transición (vertical, 6 s).",
}


def probe(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-count_frames",
        "-show_entries","stream=width,height,nb_read_frames,r_frame_rate,duration","-of","json",str(path)]))["streams"][0]


def sheet(video,out):
    stream=probe(video); frames=int(stream["nb_read_frames"])
    picks=[round(i*(frames-1)/5) for i in range(6)] if frames>=6 else list(range(frames))
    select="+".join(f"eq(n\\,{n})" for n in picks)
    cmd=["ffmpeg","-v","error","-y","-i",str(video),"-vf",f"select='{select}',scale=240:-2,tile=3x2",
         "-frames:v","1",str(out)]
    subprocess.run(cmd,check=True)


def main():
    require=lambda cond,msg: (_ for _ in ()).throw(ValueError(msg)) if not cond else None
    if len(sys.argv)!=3:
        raise SystemExit("Uso: python herramientas/preparar_revision_ciega.py <carpeta_trials> <salida>")
    source=Path(sys.argv[1]).resolve(); target=Path(sys.argv[2]).resolve()
    require(target!=source and not target.is_relative_to(source),"La salida debe estar fuera de la carpeta de ensayos")
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    trial_dirs=sorted(source.glob("trial-*"))
    require(trial_dirs,"No se encontraron carpetas trial-*")
    key={"instrucciones":"No entregar este archivo al revisor. Relaciona etiqueta ciega con ensayo.",
         "briefs":BRIEFS,"items":[]}
    hashes={}
    for index,trial in enumerate(trial_dirs,1):
        video=trial/"entrega"/"final.mp4"
        require(video.is_file(),f"Falta {video}")
        digest=hashlib.sha256(video.read_bytes()).hexdigest()
        label=f"video-{index}"
        if digest in hashes:
            label=hashes[digest]
        else:
            hashes[digest]=label
            shutil.copyfile(video,target/f"{label}.mp4")
            sheet(video,target/f"{label}-hoja.png")
        key["items"].append(dict(label=label,trial=trial.name,video=str(video),sha256=digest,
                                 brief=trial.name[-1] if trial.name[-1] in BRIEFS else None))
    briefs="\n".join(f"- **{k.upper()}**: {v}" for k,v in BRIEFS.items())
    readme=f"""# Revisión humana ciega · PAL

Gracias por revisar. No conoces qué agente ni qué configuración produjo cada vídeo; valora solo lo que ves.

## Encargos

{briefs}

Cada carpeta de ensayo recibió el mismo kit y podía usar las funciones que considerara útiles.

## Archivos

- `video-1.mp4`, `video-2.mp4`, ...: piezas finales.
- `video-N-hoja.png`: seis cuadros clave extraídos del propio MP4 para revisión rápida.
- `plantilla-revision.json`: completa una ficha por vídeo.

## Escala (1 = muy deficiente, 5 = excelente)

- `claridad`: ¿se entiende la idea sin explicación adicional?
- `ritmo`: ¿el movimiento, los cortes y la duración se sienten deliberados?
- `adecuacion_brief`: ¿cumple el objetivo, formato y restricciones del encargo?
- `acabado`: ¿encuadre, texto, audio, transiciones y artefactos están cuidados?
- `originalidad`: ¿se siente una decisión propia o un piloto automático?

Marca `0` si un criterio no aplica o no se puede juzgar. Añade notas breves y, si quieres, una preferencia global.
"""
    template={"revisor":"","fecha":"","items":[]}
    for item in key["items"]:
        if item["label"] not in [x.get("video") for x in template["items"]]:
            template["items"].append(dict(video=item["label"],
                brief=item["brief"],claridad=0,ritmo=0,adecuacion_brief=0,acabado=0,originalidad=0,notas=""))
    (target/"LEEME.md").write_text(readme,encoding="utf8")
    (target/"plantilla-revision.json").write_text(json.dumps(template,ensure_ascii=False,indent=2),encoding="utf8")
    key_path=target.parent/(target.name+"-clave.json")
    key_path.write_text(json.dumps(key,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(dict(reviewDir=str(target),keyFile=str(key_path),labels=len(template["items"])),ensure_ascii=True))


if __name__=="__main__":
    main()
