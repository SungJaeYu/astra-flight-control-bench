"""All distances m, time s, angles deg, v in m/s except calibrated airspeed in kt."""
from engine import start, Servo, wrap, math
RATE=120
CASES={'A':(False,0),'B':(False,3),'C':(True,0),'D':(True,3)}
PANEL='E N H Ve Vn Vu CAS pitch roll hdg turnRate WOW windE throttle'.split()
def inside(s):
 return abs(s['E'])<=22.5 and 0<=s['N']<=1200
def course(s):
 return math.degrees(math.atan2(s['Ve'],s['Vn']))
class Plane:
 def __init__(self,c):
  self.case=c
  self.land,w=CASES[c]
  self.x=start(self.land,w)
  self.servo=Servo()
  self.tick=0
  self.result=None
  self.rot=0.;self.td=None;self.off=None
  self.air=0;self.ground=0;self.up=0;self.banked=0;self.accepted_arc=False
  self.curr=self.state()
  self.trace=[self.curr]
 def state(self):
  x=self.x
  h=x['position/h-agl-ft']*.3048
  s=dict(t=self.tick/RATE,
    E=x['position/long-gc-rad']*6378137+(-480 if self.land else 0),
    N=x['position/lat-geod-rad']*6335439.327+(-600 if self.land else 10),
    H=h,Ve=x['velocities/v-east-fps']*.3048,Vn=x['velocities/v-north-fps']*.3048,
    Vu=-x['velocities/v-down-fps']*.3048,CAS=x['velocities/vc-kts'],
    pitch=x['attitude/theta-deg'],roll=x['attitude/phi-deg'],hdg=wrap(x['attitude/psi-deg']),
    turnRate=math.degrees(x['velocities/psidot-rad_sec']),WOW=int(x['gear/wow']),
    windE=x['atmosphere/total-wind-east-fps']*.3048, throttle=x['fcs/throttle-cmd-norm'],
    nose=int(x['gear/unit/WOW']),left=int(x['gear/unit[1]/WOW']),right=int(x['gear/unit[2]/WOW']),
    strike=int(any(x[f'contact/unit[{i}]/WOW'] for i in range(3,7))),
    elev=x['fcs/elevator-cmd-norm'],ail=x['fcs/aileron-cmd-norm'],rud=x['fcs/rudder-cmd-norm'],
    steer=x['fcs/steer-cmd-norm'],mass_lb=x['inertia/weight-lbs'])
  if not all(math.isfinite(v) for v in s.values()):raise ArithmeticError
  return s
 def score(self,s,z):
  # First gear contact is scored once. Use precontact velocity at 120 Hz.
  self.rot-=wrap(s['hdg']-z['hdg'])
  self.air=0 if s['WOW'] else self.air+1
  self.ground=self.ground+1 if s['WOW'] else 0
  self.up=self.up+1 if not s['WOW'] and s['Vu']>0 else 0
  if s['roll']<=-12:self.banked+=1
  if 160<=self.rot<=210 and self.banked>=8*RATE and s['N']<0 and s['Ve']> -15 and s['Vn']>15 and s['E']> -160:
   self.accepted_arc=True
  if s['strike']: return 'structure_strike'
  if not self.land:
   if s['WOW']:
    if not inside(s):return 'ground_excursion'
    self.off=None
   elif self.off is None:self.off=s
   if s['N']>1200:return 'overrun'
   if s['H']>=15.24 and self.up>=2*RATE:
    if abs(s['E'])>22.5:return 'climb_offset'
    if abs(course(s))>10:return 'climb_track'
    if abs(s['roll'])>12:return 'climb_bank'
    if s['CAS']<55:return 'climb_slow'
    return 'pass'
   if s['t']>=42:return 'takeoff_timeout'
  else:
   if not self.td and s['WOW']:
    self.td={**s,'sink':-z['Vu'],'trk':course(z),'rot':self.rot,'arc':self.accepted_arc}
    if not self.accepted_arc:return 'arc_incomplete'
    if not inside(s):return 'off_runway'
    if s['N']>350:return 'long_landing'
    if not (s['left'] or s['right']):return 'nose_first'
    if -z['Vu']>2:return 'hard_touch'
    if abs(s['roll'])>7:return 'touch_bank'
    if abs(course(z))>8:return 'touch_track'
    if not 48<=s['CAS']<=80:return 'touch_speed'
   if self.td:
    if not inside(s):return 'rollout_excursion'
    if self.air>=RATE*.5:return 'bounce'
    if self.tick-round(self.td['t']*RATE)>=5*RATE and self.ground>=RATE:return 'pass'
    if s['t']-self.td['t']>8:return 'unstable_rollout'
   elif s['t']>=70:return 'landing_timeout'
   elif s['N']>1200:return 'runway_passed'
  return None
 def apply(self,u):
  if self.result:raise RuntimeError("terminal")
  for _ in range(2*RATE):
   self.servo.fly(self.x,u);self.tick+=1
   s=self.state()
   self.result=self.score(s,self.curr)
   self.curr=s; self.trace.append(s)
   if self.result:break
 def panel(self):
  return [round(self.curr[k],2) for k in PANEL]
def validate(u):
 if len(u)!=4 or any(not math.isfinite(v) or not low<=v<=high for v,(low,high) in zip(u,[(-10,18),(-40,40),(0,1),(-15,15)])): raise ValueError('Invalid command range')
def show(fleet):
 return {k:v.panel() for k,v in fleet.items() if not v.result}
