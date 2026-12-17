import os
os.environ['JSBSIM_DEBUG']='0'
import jsbsim,math
d=math.degrees
def start(land,wind):
 x=jsbsim.FGFDMExec(None);x.set_debug_level(0); x.load_model('c172p')
 x.set_dt(1/120)
 for k,v in [('lat-geod-deg',0),('long-gc-deg',0),('terrain-elevation-ft',0),('h-agl-ft',80/.3048 if land else 4.7),('psi-true-deg',180 if land else 0),('vc-kts',70 if land else 0)]:
  x['ic/'+k]=v
 x.run_ic()
 x['propulsion/set-running']=-1
 x['fcs/mixture-cmd-norm']=1
 if land:
  x.do_trim(0)
  v=x['velocities/v-north-fps']
  x['ic/vw-mag-fps']=wind/.3048
  x['ic/vw-dir-deg']=90
  x['ic/psi-true-deg']=180
  x['ic/theta-deg']=x['attitude/theta-deg']
  x['ic/vn-fps']=v
  x['ic/ve-fps']=wind/.3048
  x['ic/vd-fps']=0
  x.run_ic()
 else:
  x['atmosphere/wind-east-fps']=wind/.3048
  x['fcs/left-brake-cmd-norm']=1
  x['fcs/right-brake-cmd-norm']=1
  x['fcs/throttle-cmd-norm']=.12
  for _ in range(500): x.run()
  x['fcs/left-brake-cmd-norm']=0
  x['fcs/right-brake-cmd-norm']=0
 x['atmosphere/wind-east-fps']=wind/.3048
 return x
def clip(v,b=1):return min(max(v,-b),b)
def wrap(v):return (v+180)%360-180
class Servo:
 def __init__(self):
  self.ip=0;self.ir=0;self.iy=0
 def fly(self,x,u):
  pitch,roll,throttle,hdg=u
  r=d(x['velocities/r-rad_sec'])
  dq=d(x['velocities/thetadot-rad_sec']);dp=d(x['velocities/phidot-rad_sec'])
  ey=wrap(hdg-x['attitude/psi-deg'])
  ep=pitch-x['attitude/theta-deg']
  er=roll-x['attitude/phi-deg']
  if not x['gear/wow']:
   self.ip=clip(self.ip+ep/120,5)
   self.ir=clip(self.ir+er/120,4)
  if x['gear/wow']:
   self.iy=clip(self.iy+ey/120,6)
   corr=clip(.10*ey-.052*r+.025*self.iy)
   x['fcs/steer-cmd-norm']=corr
   x['fcs/rudder-cmd-norm']=-corr
  else:
   x['fcs/steer-cmd-norm']=0
   x['fcs/rudder-cmd-norm']=0
  x['fcs/elevator-cmd-norm']=clip(-.087*ep+.021*dq-.045*self.ip)
  x['fcs/aileron-cmd-norm']=clip(.074*er-.011*dp+.055*self.ir)
  x['fcs/throttle-cmd-norm']=throttle
  if not x.run(): raise RuntimeError('JSBSim stopped')
