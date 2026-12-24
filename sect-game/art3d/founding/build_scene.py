"""Build the founding-era editable blockout with Blender in background mode."""
import bpy, math, random
from pathlib import Path
from mathutils import Vector
from math import sin, cos, exp, pi
D=Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
rng=random.Random(43)
def mat(name, rgb):
    m=bpy.data.materials.new(name); m.diffuse_color=(*rgb,1); m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*rgb,1); p.inputs['Roughness'].default_value=.88
    return m
jade=mat('Sage meadow',(.31,.46,.26)); moss=mat('Sunlit grass',(.39,.52,.28)); rock=mat('Exposed shale',(.31,.35,.32)); slate=mat('Slate roof',(.105,.17,.18)); edge=mat('Ridge ceramic',(.18,.25,.25)); stone=mat('Weathered limestone',(.54,.53,.43)); pathmat=mat('Packed earth',(.58,.47,.31)); wood=mat('Oiled timber',(.29,.14,.076)); wall=mat('Lime plaster',(.82,.76,.60)); shade=mat('Window shadow',(.095,.14,.13)); leaf=mat('Slope pine',(.16,.31,.22)); lightleaf=mat('Pine tips',(.22,.38,.25))
def group(name):
    global coll
    coll=bpy.data.collections.new(name); S.collection.children.link(coll)
def mesh(name,vs,fs,m):
    a=bpy.data.meshes.new(name); a.from_pydata(vs,[],fs); a.update(); o=bpy.data.objects.new(name,a); coll.objects.link(o); a.materials.append(m); return o
def box(name,x,y,z,w,d,h,m):
    vs=[(x+i*w/2,y+j*d/2,z+k*h) for k in (0,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    return mesh(name,vs,[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)],m)
def sm(v):
    t=min(1,max(0,v)); return t*t*(3-2*t)
# Coordinates in metres. Flat pads are authoring geometry, not visible build slots.
pads=[(7,6,8.2,5.6,8),(-9,-4,6.4,4,4.6),(0,14,5,3.6,6.2)]
def height(x,y):
    z=.75+7.2*exp(-((x-3)/22)**2-((y-6)/17)**2)+1.9*exp(-((x+17)/6)**2-((y-6)/10)**2)+.54*sin(x*.25+y*.14)+.29*cos(y*.47-x*.12)
    for a,b,w,d,h in pads:
        t=sm(1-max(0,abs(x-a)-w,abs(y-b)-d)/3.6); z=z*(1-t)+h*t
    return z

group('01 | Mountain and paths'); n=112; rings=38; vs=[(0,0,height(0,0))]; fs=[]
for i in range(1,rings+1):
    for j in range(n):
        a=j*2*pi/n; r=i/rings*(1+.065*sin(3*a+.3)+.049*cos(5*a)+.027*sin(8*a)); x=30*r*cos(a);y=23*r*sin(a);vs.append((x,y,height(x,y)))
        q=1+(i-1)*n+j; p=1+(i-1)*n+(j+1)%n
        fs.extend([(0,q,p)] if i==1 else [(q-n,q,p),(q-n,p,p-n)])
topfaces=len(fs); border=len(vs)-n
for j in range(n):
    x,y,z=vs[border+j];vs.append((x*.985,y*.985,-1.25));k=(j+1)%n;fs.append((border+j,border+n+j,border+n+k,border+k))
fs.append(tuple(reversed(range(border+n,border+2*n))));mount=mesh('Folded ridge and terraces',vs,fs,jade);mount.data.materials.append(rock);mount.data.materials.append(moss)
for f in mount.data.polygons:
    f.material_index=1 if f.index>=topfaces or f.normal.z<.79 else (2 if sin(f.center.x*.18)+cos(f.center.y*.22)>.95 else 0); f.use_smooth=f.index<topfaces
# Curved road with grade following the terrain, stays clear of building footprints.
def road(name,pts,width):
    samples=[]
    for i in range(len(pts)-1):
        a,b,c,d=[Vector(pts[max(0,min(len(pts)-1,j))]) for j in (i-1,i,i+1,i+2)]
        for k in range(12):
            t=k/12;samples.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
    samples.append(Vector(pts[-1]));v=[];f=[]
    for i,p in enumerate(samples):
        q=(samples[min(i+1,len(samples)-1)]-samples[max(0,i-1)]).normalized();per=Vector((-q.y,q.x))*width/2
        for xy in [p+per,p-per]:v.append((*xy,height(*xy)+.09))
        if i:f.append((2*i-2,2*i-1,2*i+1,2*i))
    mesh(name,v,f,pathmat)
road('Contour footpath',[(-21,-12),(-16,-12),(-10,-9),(-5,-9),(0,-7),(2,-3),(6,-1),(7,1)],1.3)
road('Dorm doorstep',[(-10,-9),(-9,-8),(-9,-6)],1)
# Hipped roof with concave slopes, kicked corners and a narrow capped ridge.
def roof(x,y,z,w,d,h):
    v=[];f=[]; steps=12
    for t in [0,.22,.52,.8,1]:
        hw=w/2-(d*.31)*t; hd=d/2*(1-.972*t);zz=z+h*(.62*t+.38*t*t)
        for side in range(4):
            for i in range(steps):
                u=i/steps; a,b=[((-1,-1),(1,-1)),((1,-1),(1,1)),((1,1),(-1,1)),((-1,1),(-1,-1))][side]; xx=(1-u)*a[0]+u*b[0];yy=(1-u)*a[1]+u*b[1];v.append((x+xx*hw,y+yy*hd,zz+.32*(abs(xx)*abs(yy))**4*(1-.65*t)))
    k=4*steps;f.append(tuple(reversed(range(k))))
    for j in range(4):
        for i in range(k):f.append((j*k+i,j*k+(i+1)%k,(j+1)*k+(i+1)%k,(j+1)*k+i))
    f.append(tuple(range(4*k,5*k)));mesh('Swept hip roof',v,f,slate);box('Ridge cap',x,y,z+h+.05,w-d*.62,.24,.16,edge)
def house(x,y,z,w,d,h,grand):
    base=.7 if grand else .35
    box('Stone footing',x,y,z-.15,w+1.4,d+1.8,base+.15,stone);box('Plinth lip',x,y,z+base-.14,w+1.65,d+2,.15,stone);floor=z+base
    box('Enclosed walls',x,y+.15,floor,w-.65,d-.55,h,wall);front=y-d/2+.425
    bays=5 if grand else 3
    for i in range(bays):
        px=x+((i+.5)/bays-.5)*(w-.8);bw=(w-.8)/bays*.68; door=i==bays//2; sill=0 if door else h*.33
        box('Door' if door else 'Lattice window',px,front-.06,floor+sill,bw,.14,h*.76-sill,wood if door else shade)
        if not door:
            for j in [-.28,0,.28]:box('Mullion',px+j*bw,front-.15,floor+sill,.06,.07,h*.76-sill,wood)
            box('Window rail',px,front-.15,floor+h*.54,bw,.07,.065,wood)
    for i in range(bays+1):
        px=x+(i/bays-.5)*(w-.25)
        for py in [y-d/2-.38,y+d/2-.12]:box('Timber post',px,py,floor,.21,.21,h+.04,wood)
    box('Front lintel',x,y-d/2-.38,floor+h-.2,w,.26,.26,wood);box('Eave fascia',x,y,floor+h,w+.55,d+.85,.22,wood)
    roof(x,y,floor+h+.15,w+2,d+2,1.9 if grand else 1.25)
    for j in range(3 if grand else 2):
        count=3 if grand else 2;box('Entry stair',x,y-d/2-1-.36*(count-j-.5),z-.08,3.2 if grand else 1.8,.38,.08+base*(j+1)/(count+1),stone)

group('02 | Sect hall');house(7,6,8,10,5.1,2.55,True)
group('03 | Disciples residence');house(-9,-4,4.6,8.3,3.0,1.82,False)
# Consolidate each building into a movable game mesh, keeping material slots editable.
for c in list(S.collection.children)[1:3]:
    objs=list(c.objects);bpy.ops.object.select_all(action='DESELECT');[o.select_set(True) for o in objs];bpy.context.view_layer.objects.active=objs[0];bpy.ops.object.join();o=bpy.context.object;o.name='sect_hall_01' if 'hall' in c.name else 'dorm_01';x,y,z=(7,6,8) if 'hall' in c.name else (-9,-4,4.6);S.cursor.location=(x,y,z);bpy.ops.object.origin_set(type='ORIGIN_CURSOR');o['asset_id']=o.name
S.cursor.location=(0,0,0)
group('04 | Hillside vegetation')
def crown(name,x,y,z,r,h,m):
    sides=8;vs=[(x+.06*r,y,z+h)];fs=[]
    for j in range(sides):
        a=2*pi*j/sides; rr=r*rng.uniform(.85,1.1);vs.append((x+rr*cos(a),y+rr*sin(a),z+rng.uniform(0,.15)))
    fs=[(0,i+1,1+(i+1)%sides) for i in range(sides)];fs.append(tuple(reversed(range(1,sides+1))));mesh(name,vs,fs,m)
for cx,cy in [(-19,5),(-14,11),(18,12),(23,1),(-21,-4),(13,-12)]:
    for k in range(4):
        x=cx+rng.uniform(-2,2);y=cy+rng.uniform(-2,2);z=height(x,y);h=rng.uniform(1.9,3.6);box('Pine trunk',x,y,z-.1,.18,.18,h*.65,wood);crown('Lower boughs',x,y,z+h*.29,h*.37,h*.55,leaf);crown('Upper boughs',x,y,z+h*.53,h*.28,h*.52,lightleaf)
objs=list(coll.objects);bpy.ops.object.select_all(action='DESELECT');[o.select_set(True) for o in objs];bpy.context.view_layer.objects.active=objs[0];bpy.ops.object.join();bpy.context.object.name='Peripheral pines'
group('05 | Review camera');camdata=bpy.data.cameras.new('Study orthographic');cam=bpy.data.objects.new('Review camera',camdata);coll.objects.link(cam);S.camera=cam;camdata.type='ORTHO';camdata.ortho_scale=71
views={'front':(22,-64,46),'side':(-58,-24,43),'back':(-24,63,46)}
def view(pos):
    cam.location=pos;cam.rotation_euler=(Vector((0,0,3.7))-cam.location).to_track_quat('-Z','Y').to_euler()
view(views['front']);S.render.engine='BLENDER_WORKBENCH';sh=S.display.shading;sh.light='STUDIO';sh.color_type='MATERIAL';sh.show_shadows=True;sh.show_cavity=True;sh.cavity_type='WORLD';sh.cavity_ridge_factor=1.1;sh.show_specular_highlight=False;sh.background_type='WORLD';S.world=bpy.data.worlds.new('Warm neutral');S.world.color=(.72,.74,.70);S.view_settings.view_transform='Standard';S.render.resolution_x=1000;S.render.resolution_y=790;S.render.resolution_percentage=100
bpy.ops.object.select_all(action='DESELECT')
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active;sp.overlay.show_overlays=False;sp.shading.color_type='MATERIAL';sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_distance=74;sp.region_3d.view_location=(0,0,3.7);sp.region_3d.view_perspective='ORTHO'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(D/'founding.blend'));bpy.ops.export_scene.gltf(filepath=str(D/'founding.glb'),export_format='GLB',export_cameras=False,export_extras=True)
for name,pos in views.items():
    view(pos);S.render.filepath=str(D/(name+'.png'));bpy.ops.render.render(write_still=True)
