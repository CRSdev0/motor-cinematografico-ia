"""Valida la revisión humana ciega y la agrega con los ensayos PAL.

Uso:
  python herramientas/agregar_revision_ciega.py <revision-completada.json> <clave.json> <evaluacion-agentes.json> <salida.json>
"""
import json
from pathlib import Path
import sys

CRITERIA=("claridad","ritmo","adecuacion_brief","acabado","originalidad")
NOTES_KEY="notas"


def main():
    if len(sys.argv)!=5:
        raise SystemExit("Uso: python herramientas/agregar_revision_ciega.py <revision.json> <clave.json> <evaluacion-agentes.json> <salida.json>")
    review=json.loads(Path(sys.argv[1]).read_text(encoding="utf8"))
    key=json.loads(Path(sys.argv[2]).read_text(encoding="utf8"))
    trials=json.loads(Path(sys.argv[3]).read_text(encoding="utf8"))
    out=Path(sys.argv[4])
    labels={item["label"]:item for item in key["items"]}
    items=review.get("items")
    if not isinstance(items,list):
        raise ValueError("La revisión requiere una lista items")
    if not isinstance(review.get("fecha"),str) or not review["fecha"].strip():
        raise ValueError("La revisión requiere fecha")
    seen=set()
    for item in items:
        video=item.get("video")
        if video not in labels:
            raise ValueError(f"Video desconocido en revisión: {video}")
        if video in seen:
            raise ValueError(f"Video duplicado en revisión: {video}")
        seen.add(video)
        if item.get("brief")!=labels[video].get("brief"):
            raise ValueError(f"{video}: brief no coincide con la clave ciega")
        for criterion in CRITERIA:
            value=item.get(criterion)
            if type(value) is not int or not 0<=value<=5:
                raise ValueError(f"{video}: {criterion} debe ser entero 0..5")
        if not isinstance(item.get(NOTES_KEY,""),str):
            raise ValueError(f"{video}: notas debe ser texto")
    missing=set(labels)-seen
    if missing:
        raise ValueError(f"Faltan videos por revisar: {sorted(missing)}")
    trial_by_id={row["trial"]:row for row in trials.get("resultados",[])}
    rows=[]
    totals={c:[] for c in CRITERIA}
    all_scores=[]
    for item in items:
        blind=labels[item["video"]]
        trial=trial_by_id.get(blind["trial"],{})
        scores={c:item[c] for c in CRITERIA}
        applicable=[v for v in scores.values() if v>0]
        total=sum(applicable)
        average=total/len(applicable) if applicable else None
        for c,v in scores.items():
            if v>0:
                totals[c].append(v)
        if average is not None:
            all_scores.append(average)
        rows.append(dict(video=item["video"],trial=blind["trial"],brief=blind.get("brief"),
                         tarea=trial.get("tarea"),technicalStatus=trial.get("technicalStatus"),
                         llamadas=trial.get("llamadas"),scores=scores,
                         total=total,average=round(average,3) if average is not None else None,
                         notas=item.get(NOTES_KEY,"")))
    means={c:round(sum(values)/len(values),3) if values else None for c,values in totals.items()}
    result=dict(
        fechaRevision=review["fecha"],
        revisor=review.get("revisor") or "anónimo",
        escala="1 muy deficiente .. 5 excelente; 0 = no aplica/no juzgable",
        alcance="Un revisor humano, tres videos, un ensayo por encargo. Es un piloto de evaluación, no un estudio confirmatorio.",
        mediaPorCriterio=means,
        mediaGlobal=round(sum(all_scores)/len(all_scores),3) if all_scores else None,
        videos=rows,
        limites=[
            "Un solo revisor humano y una sesión de agente por encargo (el protocolo ideal pedía dos sesiones por encargo).",
            "La plantilla del revisor muestra la letra del brief de cada vídeo, aunque no qué ensayo ni qué configuración lo produjo.",
            "Las puntuaciones son subjetivas y de una única persona; no se presentan como evidencia estadística.",
            "La revisión se hizo después de corregir bugs encontrados por los agentes; los videos se generaron con el kit previo a esas correcciones y workarounds.",
        ],
        fuenteRevision=str(Path(sys.argv[1]).resolve()),
        clave=str(Path(sys.argv[2]).resolve()),
        evaluacionAgentes=str(Path(sys.argv[3]).resolve()),
    )
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps({k:result[k] for k in ("fechaRevision","revisor","mediaGlobal","mediaPorCriterio")},ensure_ascii=True))


if __name__=="__main__":
    main()
