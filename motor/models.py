"""GLB autocontenido. El plan referencia exclusivamente archivos por contenido."""
from contextlib import redirect_stdout
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys

from .scene import require, vec

LIMIT = 64 * 1024 * 1024
ANIM_FPS = 30


def clip_info(doc):
    """Clips internos con el reloj de muestreo de panda3d-gltf (30 fps)."""
    accessors=doc.get("accessors",[])
    result={}
    for index,anim in enumerate(doc.get("animations",[])):
        name=anim.get("name") or f"anim{index}"
        require(isinstance(name,str) and 0<len(name)<=128 and name.strip()==name,
                f"Nombre de animación inválido: {name!r}")
        require(name not in result,f"Animación duplicada en el GLB: {name}")
        seconds=0.0
        for sampler in anim.get("samplers",[]):
            try:
                accessor=accessors[sampler["input"]]
                seconds=max(seconds,float(accessor.get("max",[0])[-1]))
            except (KeyError,IndexError,TypeError,ValueError):
                raise ValueError(f"Animación {name}: muestras de tiempo inválidas")
        require(math.isfinite(seconds) and seconds>=0,f"Animación {name}: duración inválida")
        result[name]=dict(fps=ANIM_FPS,frames=max(1,math.ceil(seconds*ANIM_FPS)),seconds=round(seconds,6))
    return result


def inspect_file(path, expected=None):
    require(path.is_file() and 28 <= path.stat().st_size <= LIMIT, f"GLB ausente o tamaño fuera de 28 bytes..64 MiB: {path}")
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    require(expected is None or digest == expected, f"GLB modificado: {path.name}")
    magic, version, size, n, tag = struct.unpack_from("<4sIII4s",data)
    require((magic,version,size,tag)==(b"glTF",2,len(data),b"JSON") and 20+n+8 <= size, "Se requiere GLB 2.0 con JSON y BIN")
    doc = json.loads(data[20:20+n])
    length, kind = struct.unpack_from("<I4s",data,20+n)
    require(kind==b"BIN\0" and length+28+n==size and doc["asset"]["version"]=="2.0","BIN inválido")
    require(len(doc["buffers"])==1 and "uri" not in doc["buffers"][0] and doc["buffers"][0]["byteLength"]<=length,
            "Reexporta el GLB con un solo buffer integrado")
    for view in doc.get("bufferViews",[]):
        offset = view.get("byteOffset",0)
        require(view["buffer"]==0 and 0<=offset<offset+view["byteLength"]<=length,"Vista de buffer inválida")
    for tex in doc.get("images",[]):
        require("uri" not in tex and "bufferView" in tex and tex.get("mimeType") in ("image/png","image/jpeg"),
                "Solo se admiten texturas PNG/JPEG integradas en el BIN")
    unsupported = set(doc.get("extensionsRequired",[]))-{"KHR_materials_unlit"}
    require(not unsupported, f"Extensiones requeridas incompatibles: {sorted(unsupported)}")
    require(doc.get("meshes") and doc.get("scenes"),"GLB sin escena o mallas")
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            require("POSITION" in primitive["attributes"],"Malla sin POSITION")
    clip_info(doc)
    return digest,doc


def load(path,material="original",animations=False):
    from .scene import recolor
    from panda3d import core as p
    import gltf
    original=None
    if animations:
        # panda3d-gltf 1.3.0 usa max(...,1) en la interpolación lineal. Corregir
        # durante la carga conserva el resto del conversor sin tocar .deps.
        from gltf import _converter
        original=_converter.get_lerp_factor
        def lerp_factor(t,last,next_time):
            return 1.0 if next_time==last else max(0.0,min(1.0,(t-last)/(next_time-last)))
        _converter.get_lerp_factor=lerp_factor
    try:
        with redirect_stdout(sys.stderr):
            settings = gltf.GltfSettings(no_srgb=True,legacy_materials=True,skip_animations=not animations,animation_fps=ANIM_FPS)
            model = p.NodePath(gltf.load_model(str(path.resolve()),settings))
    finally:
        if original is not None:
            _converter.get_lerp_factor=original
    # TinyDisplay no evalúa PBR. Conservar albedo, texturas y color de vértice.
    seen = set()
    for part in model.findAllMatches("**/+GeomNode"):
        node = part.node()
        if node.this in seen:
            continue
        seen.add(node.this)
        for j in range(node.getNumGeoms()):
            if isinstance(material,dict) and "tile" in material:
                from .materials import project_tile
                project_tile(node.modifyGeom(j).modifyVertexData(),material["tile"],p)
            state = node.getGeomState(j)
            mat = state.getAttrib(p.MaterialAttrib)
            if mat and mat.getMaterial() and mat.getMaterial().hasDiffuse():
                c = mat.getMaterial().getDiffuse()
                rgb = [max(0,v)**(1/2.2) for v in list(c)[:3]]
                rgba = p.LColor(*recolor(rgb,material), c[3])
                node.setGeomState(j,state.setAttrib(p.ColorScaleAttrib.make(rgba)))
                continue
            if material!="original":
                node.setGeomState(j,state.setAttrib(p.ColorScaleAttrib.make(p.LColor(*recolor([1]*3,material),1))))
    return model


def bind_animations(model):
    """Asocia cada AnimBundle interno a su Character. Devuelve rigs independientes."""
    from panda3d import core as p
    flags=p.PartGroup.HMF_ok_wrong_root_name|p.PartGroup.HMF_ok_part_extra|p.PartGroup.HMF_ok_anim_extra
    rigs=[]
    for path in model.findAllMatches("**/+Character"):
        character=path.node()
        controls={}
        for bundle_path in path.findAllMatches("**/+AnimBundleNode"):
            anim=bundle_path.node().getBundle()
            for index in range(character.getNumBundles()):
                bundle=character.getBundle(index)
                control=bundle.bind_anim(anim,flags)
                if control is not None:
                    bundle.set_control_effect(control,0.0)
                    controls.setdefault(anim.getName(),[]).append((bundle,control))
        if controls:
            rigs.append((character,controls))
    return rigs


def apply_animations(rigs,clip=None,frame=0.0):
    for character,controls in rigs:
        for name,entries in controls.items():
            active=name==clip
            for bundle,control in entries:
                bundle.set_control_effect(control,1.0 if active else 0.0)
                if active:
                    control.pose(float(frame))
                bundle.force_update()
        character.force_update()


def measure(path):
    digest, doc = inspect_file(path)
    model = load(path)
    bounds = model.getTightBounds()
    require(bounds,"El modelo no tiene geometría visible")
    low, high = [vec(list(v)) for v in bounds]
    pivot = [(low[0]+high[0])/2,(low[1]+high[1])/2,low[2]]
    local = [[v-o for v,o in zip(x,pivot)] for x in (low,high)]
    require(max(high[i]-low[i] for i in range(3))>1e-6,"Geometría sin dimensiones")
    info = dict(glb=digest,bounds=local,pivot=pivot)
    clips=clip_info(doc)
    morphs=sum(len(primitive.get("targets",[])) for mesh in doc["meshes"] for primitive in mesh["primitives"])
    stats = dict(sha256=digest,meshes=len(doc["meshes"]),materials=len(doc.get("materials",[])),
                 textures=len(doc.get("images",[])),animations=len(clips),clips=clips,
                 skins=len(doc.get("skins",[])),morphs=morphs,ignoredAnimations=0,
                 dimensions=[a-b for a,b in zip(high,low)])
    return info,stats


def asset_path(directory, digest):
    require(isinstance(digest,str) and re.fullmatch("[0-9a-f]{64}",digest), "Hash GLB inválido")
    require(directory is not None,"Falta la carpeta del plan")
    root = Path(directory).resolve()
    path = root/"assets"/(digest+".glb")
    require(path.resolve()==path,"No se aceptan enlaces externos en assets")
    return path
