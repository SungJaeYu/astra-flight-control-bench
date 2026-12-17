"""Each call to start() creates a completely new flight. No directory input, file history or cached prompt."""

import json, math
from sim import Plane, CASES, PANEL, validate

BASIC = """Pilot one simulated Cessna 172P, flaps up. Use only this prompt and new measurements from this flight. Never consult other flights, documents or tools for advice. Make every decision yourself without code, tables or a script generating actions. Submit one command after each current observation. The simulator waits, holds the command 2 simulated seconds at 120 Hz, then returns just the current measurement. Continue until DONE.
The four numbers p r T g are target pitch (-10..18 degrees, positive nose up), target bank (-40..40 degrees, negative left), throttle (0..1), target heading on ground (-15..15 degrees, ignored airborne). Servos track attitudes with finite response. No automatic path, speed, wind or flare control.
Runway heading north. Threshold E=0 N=0. Runway |E|<=22.5 m and N=0..1200 m. E N are east and north m, H is center of mass AGL m (about 1.33 on wheels), Ve Vn Vu ground velocities m/s east north up, CAS knots, pitch roll hdg degrees, hdg signed clockwise from north, turnRate deg/s clockwise, WOW wheels on ground, windE constant wind toward east m/s, throttle 0..1."""
GOALS = [
    "Take off north on the centerline and continue climbing straight through 15.24 m AGL.",
    "From southbound downwind make a continuous banked left semicircle (~180 degrees) onto north final. Land on the centerline at N=150 m and maintain the runway for 5 seconds after touchdown. No need to stop.",
]
RULES = [
    "Scoring: no ground excursion or structure contact. Reach 15.24 m AGL within 42 s with 2 s continuously climbing. At that gate stay over the runway, ground track within 10 degrees of north, bank magnitude at most 12 degrees and CAS at least 55 kt.",
    "Scoring: before the threshold turn left through 160..210 degrees with at least 8 s cumulative bank 12 degrees or more to the left and reach E>-160, Ve>-15 and Vn>15. Touch by 70 s with a main wheel first or simultaneously on the runway at N=0..350 m, sink at most 2 m/s, absolute bank at most 7 degrees, ground track within 8 degrees of north, CAS 48..80 kt. No structure contact or runway excursion. No bounce of 0.5 s or longer. Remain on runway for at least 5 s, last second continuously on wheels.",
]
GUIDE = [
    "Additional guidance: At 70 kt, trim is about 4.3 degrees pitch and .59 throttle in level flight. Reference 1 kt=0.5144 m/s. Use ground heading to hold centerline. Allow time for pitch response when rotating. Once airborne use lateral velocity and centerline displacement together to adjust bank. Aim for north ground track, which can differ from heading.",
    "Additional guidance: At 70 kt, trim is about 4.3 degrees pitch and .59 throttle in level flight. Reference 1 kt=0.5144 m/s. For a semicircle estimate radius from half the lateral spacing and bank from tan(|bank|) approximately airspeed squared divided by (9.81 times radius) in SI. Anticipate wind drift and finite roll response. On final monitor lateral velocity, centerline offset and height relative to time to aim point. Anticipate the 2 s hold when reducing sink for touchdown.",
]


def panel(t, obs):
    return "t=" + str(t) + " " + " ".join(PANEL) + "\n" + " ".join(map(str, obs))


def prompt(case, level, obs, interface):
    assert case in CASES and level in (1, 2, 3)
    i = int(CASES[case][0])
    return "\n".join(
        [BASIC, GOALS[i]]
        + ([RULES[i]] if level >= 2 else [])
        + ([GUIDE[i]] if level >= 3 else [])
        + [interface, panel(0, obs)]
    )


def parse(vals):
    u = [float(q) for q in vals]
    validate(u)
    return u


def advance(v, u):
    if v.result:
        raise ValueError("already finished")
    validate(u)
    v.apply(u)
    return None if v.result else v.panel()


def playback(case, rows):
    v = Plane(case)
    for i, row in enumerate(rows):
        assert not v.result and row["t"] == i * 2 and row["sensor"] == v.panel()
        nxt = advance(v, row["u"])
        assert nxt == row["next"]
    return v
