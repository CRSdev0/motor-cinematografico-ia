"""Mini-escenas aisladas para planos explicativos."""
from copy import deepcopy
from pathlib import Path
from .events import write
from .scene import Scene, read, require


COMMANDS={"set":"Definir, consultar o quitar una mini-escena aislada"}


def arguments(c,cmd):
    c.add_argument("name",nargs="?",help="Nombre del conjunto. Omítelo para listarlos")
    c.add_argument("--file",type=Path,help="JSON nuevo con entities y environment opcional")
    c.add_argument("--remove",action="store_true",help="Quitar el conjunto si ningún plano lo usa")
    c.add_argument("--replace",action="store_true",help="Sustituir un conjunto existente")
    c.add_argument("--dry-run",action="store_true")


def summary(name,spec):
    return dict(name=name,entities=list(spec["entities"]),count=len(spec["entities"]),
                environment=sorted(spec.get("environment",{})))


def run(scene,a):
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Guarda el plan fuera del mundo")
    if a.name is None:
        require(not (a.file or a.remove or a.replace),"Indica un nombre de conjunto")
        return dict(sets=[summary(n,s) for n,s in scene.sets.items()],guide="CONJUNTOS.md")
    sets=scene.plan.setdefault("sets",{})
    if a.remove:
        require(not (a.file or a.replace),"Usa --remove sin --file ni --replace")
        require(a.name in sets,"Conjunto desconocido")
        removed=sets.pop(a.name)
        candidate=Scene(scene.root,scene.plan,path.parent)
        result=dict(removed=a.name,entities=len(removed["entities"]),plan=str(path))
    else:
        require(a.file is not None,"Indica --file o --remove")
        require(a.replace or a.name not in sets,"El conjunto ya existe. Usa --replace para sustituirlo")
        data=read(a.file)
        require(isinstance(data,dict) and set(data)<={"entities","environment"} and
                isinstance(data.get("entities"),dict) and data["entities"],
                "El archivo del conjunto requiere entities y, opcionalmente, environment")
        sets[a.name]=deepcopy(data)
        candidate=Scene(scene.root,scene.plan,path.parent)
        result=dict(set=summary(a.name,candidate.sets[a.name]),plan=str(path))
    if not a.dry_run:
        write(path,scene.plan)
    result["saved"]=not a.dry_run
    return result
