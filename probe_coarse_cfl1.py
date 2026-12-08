#!/usr/bin/env python
"""Quick test: coarse mesh, CFL=1.0, 500 iterations."""
import sys, os, shutil, subprocess
sys.path.insert(0, r'C:\AeroForge\src')
import numpy as np
import gmsh
from aeroforge.geometry import naca4
from aeroforge.cfd.su2.export_s2b import export_mesh_to_su2b, validate_su2b_file
from aeroforge.cfd.su2.config import SU2MeshExportConfig
from pathlib import Path

geom = naca4.naca4_coordinates('0012', num_points=100, chord=1.0)
gmsh.initialize(['gmsh','-v','0'])
gmsh.model.add('naca0012')
pts=[]
for i in range(len(geom.x_lower)):
    pts.append(gmsh.model.geo.addPoint(float(geom.x_lower[i]),float(geom.y_lower[i]),0.0,0.05))
for i in range(len(geom.x_upper)-2,0,-1):
    pts.append(gmsh.model.geo.addPoint(float(geom.x_upper[i]),float(geom.y_upper[i]),0.0,0.05))
lines=[]
for i in range(len(pts)-1):
    lines.append(gmsh.model.geo.addLine(pts[i],pts[i+1]))
lines.append(gmsh.model.geo.addLine(pts[-1],pts[0]))
cl=gmsh.model.geo.addCurveLoop(lines)
asurf=gmsh.model.geo.addPlaneSurface([cl])
ff=5.0
ffp=[gmsh.model.geo.addPoint(-ff,-ff,0.0,0.5),gmsh.model.geo.addPoint(ff,-ff,0.0,0.5),
     gmsh.model.geo.addPoint(ff,ff,0.0,0.5),gmsh.model.geo.addPoint(-ff,ff,0.0,0.5)]
ffl=[gmsh.model.geo.addLine(ffp[0],ffp[1]),gmsh.model.geo.addLine(ffp[1],ffp[2]),
     gmsh.model.geo.addLine(ffp[2],ffp[3]),gmsh.model.geo.addLine(ffp[3],ffp[0])]
fcl=gmsh.model.geo.addCurveLoop(ffl)
fsurf=gmsh.model.geo.addPlaneSurface([fcl,cl])
gmsh.model.geo.synchronize()
gmsh.model.addPhysicalGroup(1,lines,1); gmsh.model.setPhysicalName(1,1,'airfoil_wall')
gmsh.model.addPhysicalGroup(1,[ffl[3]],2); gmsh.model.setPhysicalName(1,2,'inlet')
gmsh.model.addPhysicalGroup(1,[ffl[1]],3); gmsh.model.setPhysicalName(1,3,'outlet')
gmsh.model.addPhysicalGroup(1,[ffl[2]],4); gmsh.model.setPhysicalName(1,4,'farfield_upper')
gmsh.model.addPhysicalGroup(1,[ffl[0]],5); gmsh.model.setPhysicalName(1,5,'farfield_lower')
gmsh.model.addPhysicalGroup(2,[fsurf],6); gmsh.model.setPhysicalName(2,6,'fluid')
gmsh.model.mesh.generate(2)
nt,ntc,_=gmsh.model.mesh.get_nodes()
si=np.argsort(nt); nt_s=nt[si]; co=ntc.reshape(-1,3)[si]
nti={int(t):i for i,t in enumerate(nt_s)}
et,etags,enodes=gmsh.model.mesh.get_elements(2,fsurf)
conn_list=[]
for et_,etl,nl in zip(et,etags,enodes):
    if int(et_)==2:
        ar=np.asarray(nl,dtype=np.int64).reshape(len(etl),3)
        for r in ar: conn_list.extend([nt_s[int(n)] for n in r])
vol_el={2:(np.array(conn_list,dtype=np.int32),5)}
vol_elem_list=[]
n_nodes=3
n_elem=len(conn_list)//3
for i in range(n_elem):
    c=conn_list[i*3:(i+1)*3]; vol_elem_list.append((5,[int(c)+1 for c in c]))
from collections import defaultdict
ec=defaultdict(int); e2e={}
for ei,(st,conn) in enumerate(vol_elem_list):
    for ei2 in range(3):
        n1,n2=conn[ei2],conn[(ei2+1)%3]; p=(min(n1,n2),max(n1,n2)); ec[p]+=1; e2e[p]=(ei+1,ei2+1)
bp={p for p,c in ec.items() if c==1}
me={'airfoil_wall':[],'inlet':[],'outlet':[],'farfield_upper':[],'farfield_lower':[]}
for p in bp:
    n1,n2=p; x1,y1=co[n1-1,0],co[n1-1,1]; x2,y2=co[n2-1,0],co[n2-1,1]
    xm=(x1+x2)/2; ym=(y1+y2)/2
    if xm<-4.9: me['inlet'].append(e2e[p])
    elif xm>4.9: me['outlet'].append(e2e[p])
    elif ym>4.9: me['farfield_upper'].append(e2e[p])
    elif ym<-4.9: me['farfield_lower'].append(e2e[p])
    else: me['airfoil_wall'].append(e2e[p])
gmsh.finalize()
from aeroforge.cfd.su2.export_s2b import export_mesh_to_su2b, validate_su2b_file
from aeroforge.cfd.su2.config import SU2MeshExportConfig
config=SU2MeshExportConfig(marker_mapping={'airfoil_wall':'airfoil_wall','inlet':'inlet','outlet':'outlet','farfield_upper':'farfield_upper','farfield_lower':'farfield_lower'})
rp=export_mesh_to_su2b(r'C:\AeroForge\probe_coarse_cfl1\mesh.su2b',co,vol_el,me,config)
print('Exported:', rp)
wr=Path(r'C:\AeroForge\probe_coarse_cfl1'); wr.mkdir(exist_ok=True)
cfg=f'''% SU2 8.6.0 config - coarse mesh, CFL=1.0
SOLVER= INC_RANS
KIND_TURB_MODEL= SST
MATH_PROBLEM= DIRECT
RESTART_SOL= NO
TIME_MARCHING= NO
INC_DENSITY_INIT= 1.225
INC_VELOCITY_INIT= ( 29.9817248106, 1.0469849011, 0.0 )
INC_INLET_TYPE= VELOCITY_INLET
INC_OUTLET_TYPE= PRESSURE_OUTLET
VISCOSITY_MODEL= CONSTANT_VISCOSITY
MU_CONSTANT= 1.7894e-05
REF_ORIGIN_MOMENT_X= 0.25
REF_ORIGIN_MOMENT_Y= 0.0
REF_ORIGIN_MOMENT_Z= 0.0
REF_LENGTH= 1.0
REF_AREA= 1.0
MARKER_HEATFLUX= ( airfoil_wall, 288.15 )
MARKER_FAR= ( farfield_upper, farfield_lower )
MARKER_INLET= ( inlet, 29.9817248106, 1.0469849011, 300.0, 0.00036504, 2499.02 )
MARKER_OUTLET= ( outlet, 0.0 )
MARKER_PLOTTING= ( airfoil_wall )
MARKER_MONITORING= ( airfoil_wall )
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CFL_NUMBER= 1.0
CFL_ADAPT= NO
ITER= 500
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= LU_SGS
LINEAR_SOLVER_ERROR= 1E-6
LINEAR_SOLVER_ITER= 10
CONV_NUM_METHOD_FLOW= FDS
MUSCL_FLOW= YES
SLOPE_LIMITER_FLOW= VENKATAKRISHNAN
JST_SENSOR_COEFF= ( 0.5, 0.02 )
TIME_DISCRE_FLOW= EULER_IMPLICIT
CONV_NUM_METHOD_TURB= SCALAR_UPWIND
MUSCL_TURB= NO
SLOPE_LIMITER_TURB= VENKATAKRISHNAN
TIME_DISCRE_TURB= EULER_IMPLICIT
CONV_RESIDUAL_MINVAL= -12
CONV_STARTITER= 100
CONV_CAUCHY_ELEMS= 100
CONV_CAUCHY_EPS= 1E-10
MESH_FILENAME= mesh.su2b
MESH_FORMAT= SU2B
SOLUTION_FILENAME= solution_flow
CONV_FILENAME= history
VOLUME_FILENAME= flow
SURFACE_FILENAME= surface_flow
TABULAR_FORMAT= CSV
WRT_FORCES_BREAKDOWN= YES
OUTPUT_WRT_FREQ= 100
SCREEN_WRT_FREQ_INNER= 25
SCREEN_OUTPUT= ( INNER_ITER, RMS_RES, LIFT, DRAG )
'''
(wr/'case.cfg').write_text(cfg,encoding='utf-8')
print('Config written')
print('Mesh file exists:', (wr/'mesh.su2b').exists())
print('Run: SU2_CFD.exe case.cfg in', wr)
