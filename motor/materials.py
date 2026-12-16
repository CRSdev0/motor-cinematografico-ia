"""Materiales portables. Las operaciones de color se calculan al cargar la malla."""
import argparse
from pathlib import Path
import re
from .scene import MATERIALS, number, require, read, mix, Scene

LIBRARY=Path("biblioteca")/"materiales"

COMMANDS={"material":"Crear o importar un material dentro del plan",
          "materials":"Consultar materiales y exportar una receta JSON"}


def rgb(code):
    require(isinstance(code,str) and re.fullmatch("#?[0-9a-fA-F]{6}",code),
            "Usa colores RGB hexadecimales de seis cifras, por ejemplo 32D4B0")
    return [v/255 for v in bytes.fromhex(code.lstrip("#"))]


def unit(v):
    return number(v) and 0<=v<=1


def validate(name,data):
    require(re.fullmatch(r"[a-zA-Z0-9_.-]+",name) and name not in MATERIALS,
            f"Nombre reservado o invalido: {name}. Usa letras, numeros, punto, guion o _")
    require(isinstance(data,dict) and data and not set(data)-{"layers","alpha","emissive","tile"},
            f"{name}: usa layers, alpha, emissive o tile. Consulta MATERIALES.md")
    require(unit(data.get("alpha",1)) and type(data.get("emissive",False)) is bool,
            f"{name}: alpha entre 0 y 1, emissive booleano")
    layers=data.get("layers",[])
    require(isinstance(layers,list),f"{name}: layers debe ser una lista")
    for j,layer in enumerate(layers):
        ref=f"{name}.layers[{j}]"
        ops={"ramp","matrix","add","multiply","contrast","gamma"}
        require(isinstance(layer,dict) and ops.intersection(layer) and
                not set(layer)-ops-{"match","tolerance","mix"},f"{ref}: operacion desconocida o ausente")
        require(unit(layer.get("mix",1)) and unit(layer.get("tolerance",0)),f"{ref}: mix y tolerance entre 0 y 1")
        if "match" in layer:
            rgb(layer["match"])
        else:
            require("tolerance" not in layer,f"{ref}: tolerance requiere match")
        if "ramp" in layer:
            require(isinstance(layer["ramp"],list) and layer["ramp"],f"{ref}: ramp necesita colores")
            for code in layer["ramp"]:
                rgb(code)
        for field in ("multiply","add","matrix"):
            if field in layer:
                v=layer[field]
                require(isinstance(v,list) and len(v)==(9 if field=="matrix" else 3) and all(map(number,v)),
                        f"{ref}: {field} requiere 3 numeros o 9 para matrix")
        require(number(layer.get("contrast",1)) and number(layer.get("gamma",1)) and layer.get("gamma",1)>0,
                f"{ref}: contrast numerico y gamma positivo")
    if "tile" in data:
        tile=data["tile"]
        require(isinstance(tile,dict) and not set(tile)-{"rows","size","plane"},f"{name}: tile admite rows, size y plane")
        rows=tile.get("rows")
        require(isinstance(rows,list) and rows and isinstance(rows[0],list) and
                all(isinstance(row,list) and len(row)==len(rows[0]) for row in rows),
                f"{name}: rows debe ser una matriz rectangular de colores")
        require(all(n in (1,2,4,8,16,32,64,128,256) for n in (len(rows),len(rows[0]))),
                f"{name}: ancho y alto de tile deben ser potencias de 2 hasta 256")
        for row in rows:
            for code in row:
                rgb(code)
        size=tile.get("size",1)
        require(number(size) and size>=.001 and tile.get("plane","xy") in ("xy","xz","yz"),
                f"{name}: size desde 0.001 y plane xy, xz o yz")


def shade(source,spec):
    color=source
    for layer in spec.get("layers",[]):
        if "match" in layer and max(abs(a-b) for a,b in zip(source,rgb(layer["match"])))>layer.get("tolerance",0):
            continue
        v=color
        if "matrix" in layer:
            m=layer["matrix"]
            v=[sum(x*y for x,y in zip(v,m[j:j+3])) for j in (0,3,6)]
        v=[min(1,max(0,((x*k+b)-.5)*layer.get("contrast",1)+.5))**(1/layer.get("gamma",1))
           for x,k,b in zip(v,layer.get("multiply",[1]*3),layer.get("add",[0]*3))]
        if "ramp" in layer:
            ramp=layer["ramp"]
            t=min(1,sum(x*y for x,y in zip(v,(.213,.715,.072))))*(len(ramp)-1)
            i=int(t)
            v=mix(rgb(ramp[i]),rgb(ramp[min(i+1,len(ramp)-1)]),t-i)
        color=mix(color,v,layer.get("mix",1))
    return color


def arguments(c,name):
    if name=="materials":
        c.add_argument("--name")
        c.add_argument("--export",type=Path)
        return
    c.add_argument("--name",required=True)
    src=c.add_mutually_exclusive_group()
    src.add_argument("--colors",nargs="+",help="RGB hex de sombras a luces. Un color da un acabado plano")
    src.add_argument("--library",help="Nombre en biblioteca/materiales")
    src.add_argument("--file",type=Path,help="Receta JSON para incrustar")
    c.add_argument("--alpha",type=float)
    c.add_argument("--emissive",action=argparse.BooleanOptionalAction,default=None)
    c.add_argument("--replace",action="store_true")
    c.add_argument("--dry-run",action="store_true")


def run(scene,a):
    from .events import write
    from .review import write_new
    name=a.name
    if a.cmd=="materials":
        result=dict(builtin=list(MATERIALS),custom=sorted(scene.materials),library=sorted(p.stem for p in LIBRARY.glob("*.json")),guide="MATERIALES.md")
        if name is not None:
            require(name in scene.materials,"Selecciona una receta del plan con materials --name")
            result.update(name=name,definition=scene.materials[name])
        if a.export:
            path=a.export.resolve()
            require(name and path.suffix.lower()==".json" and not path.is_relative_to(scene.root) and not path.exists(),
                    "Usa --name y --export con un JSON nuevo fuera del mundo")
            write_new(path,scene.materials[name])
            result["export"]=str(path)
        return result
    path=a.plan.resolve()
    require(path.suffix.lower()==".json" and not path.is_relative_to(scene.root),"Usa un plan .json fuera del mundo")
    require(name not in scene.materials or a.replace,"Nombre ocupado. Usa --replace para actualizar sus instancias")
    if a.library is not None:
        require(re.fullmatch(r"[a-zA-Z0-9_.-]+",a.library),"Indica el nombre sin ruta o usa --file")
        a.file=LIBRARY/(a.library+".json")
    spec=read(a.file) if a.file else {}
    require(isinstance(spec,dict),"La receta debe ser un objeto JSON")
    if a.colors:
        spec["layers"]=[dict(ramp=a.colors)]
    for key in ("alpha","emissive"):
        if getattr(a,key) is not None:
            spec[key]=getattr(a,key)
    scene.plan.setdefault("materials",{})[name]=spec
    Scene(scene.root,scene.plan,path.parent)
    if not a.dry_run:
        write(path,scene.plan)
    return dict(name=name,saved=not a.dry_run,apply=f"edit --id ID --material {name}",
                samples=[[round(c*255) for c in shade([x]*3,spec)] for x in (0,.25,.5,.75,1)])


def make_tile(tile,p):
    rows=tile["rows"]
    img=p.PNMImage(len(rows[0]),len(rows),3)
    for y,row in enumerate(rows):
        for x,code in enumerate(row):
            img.setXel(x,y,*rgb(code))
    tex=p.Texture("material")
    tex.load(img)
    tex.setMinfilter(p.Texture.FTNearest)
    tex.setMagfilter(p.Texture.FTNearest)
    return tex


def project_tile(data,tile,p):
    # Coordenadas fijas en la malla para que la textura viaje con el objeto.
    uv=p.InternalName.getTexcoord()
    if not data.getFormat().hasColumn(uv):
        fmt=p.GeomVertexFormat(data.getFormat())
        array=p.GeomVertexArrayFormat()
        array.addColumn(uv,2,p.Geom.NTFloat32,p.Geom.CTexcoord)
        fmt.addArray(array)
        data.setFormat(p.GeomVertexFormat.registerFormat(fmt))
    u,v=["xyz".index(axis) for axis in tile.get("plane","xy")]
    factor=1/tile.get("size",1)
    writer=p.GeomVertexWriter(data,uv)
    reader=p.GeomVertexReader(data,"vertex")
    while not reader.isAtEnd():
        point=reader.getData3()
        writer.setData2(point[u]*factor,point[v]*factor)
