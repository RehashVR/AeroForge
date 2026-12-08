import sys
sys.path.insert(0, r'C:\AeroForge\src')
from aeroforge.cfd.su2.case_run import farfield_turbulence
import inspect
print(inspect.getsource(farfield_turbulence))
