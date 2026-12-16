"""Transformaciones de Panda (Z, X, Y) y cajas orientadas sin librerías gráficas."""
from itertools import product
import math


def rotation(h,p,r):
    h,p,r = map(math.radians,(h,p,r))
    a,b,c,d,e,f = math.cos(h),math.sin(h),math.cos(p),math.sin(p),math.cos(r),math.sin(r)
    return ((a*e-b*d*f,-b*c,a*f+b*d*e),
            (b*e+a*d*f,a*c,b*f-a*d*e),
            (-c*f,d,c*e))


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def rotate(matrix,v):
    return [dot(row,v) for row in matrix]


def compose(parent,child):
    rows = [rotate(parent,col) for col in zip(*child)]
    m = list(zip(*rows))
    p = math.asin(max(-1,min(1,m[2][1])))
    if abs(math.cos(p)) < 1e-7:
        return math.degrees(math.atan2(m[1][0],m[0][0])),math.degrees(p),0
    return math.degrees(math.atan2(-m[0][1],m[1][1])),math.degrees(p),math.degrees(math.atan2(-m[2][0],m[2][2]))


def orient(state):
    return rotation(state["heading"],state["pitch"],state["roll"])


def axes(scale):
    return scale if isinstance(scale,list) else [scale]*3


def linear(state):
    if "matrix" in state:
        return state["matrix"]
    scale=axes(state["scale"])
    return [[v*s for v,s in zip(row,scale)] for row in orient(state)]


def inverse(m):
    def cross(a,b):
        return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
    a,b,c=m
    cols=cross(b,c),cross(c,a),cross(a,b)
    det=dot(a,cols[0])
    return [[x/det for x in row] for row in zip(*cols)]


def corners(state,bounds):
    matrix = linear(state)
    return [[x+y for x,y in zip(state["pos"],rotate(matrix,v))]
            for v in product(*zip(*bounds))]


def aabb(state,bounds):
    axes = list(zip(*corners(state,bounds)))
    return list(map(min,axes)),list(map(max,axes))
