"""Deterministic outer-loop controller for this JSBSim scenario only."""

from math import atan2, cos, radians, degrees, hypot, pi


def clip(x, low, high):
    return min(high, max(low, x))


class PID:
    def __init__(self, kp, ki, kd, limit):
        self.kp, self.ki, self.kd, self.limit = kp, ki, kd, limit
        self.acc = 0.0

    def update(self, error, rate):
        # Integrate for one command hold. Rate is measured or estimated from the panel.
        self.acc = clip(self.acc + 2 * error, -self.limit, self.limit)
        return self.kp * error + self.ki * self.acc + self.kd * rate


class Pilot:
    def __init__(self, landing):
        self.landing = landing
        self.steer = PID(0.65, 0.03, 0.8, 10)
        self.bank = PID(0.38, 0.008, 2.2, 40)
        self.height = PID(0.49, 0.017, 0.33, 15)
        self.speed = PID(0.025, 0.002, 0.01, 30)
        self.last = None
        self.final = False

    def command(self, panel):
        e, n, h, ve, vn, vu, cas, pitch, roll, hdg, yaw, wow, wind, throttle = panel
        g = clip(self.steer.update(-e, -ve), -12, 12) if wow else 0
        if not self.landing:
            # Ground track feedback, rotation bias and a separate airborne bank loop.
            p = 0 if cas < 48 else 10
            bank = (
                (clip(5 - 1.15 * wind, -6, 7) if p else 0)
                if wow
                else self.bank.update(-e, -ve)
            )
            return p, clip(bank, -10, 10), 1, g
        if wow:
            return 1, 0, 0, g
        # Left semicircle centered at (-240, -600), then a straight final.
        radius = 240
        x, y = e + radius, n + 600
        angle = atan2(-y, -x)
        gs = hypot(ve, vn)
        if angle < 0 and x < 0:
            angle = 0
        # Lead rollout by 1.55 s to account for the hold and servo lag.
        if x > 0 and (angle < 0 or pi - angle < gs * 1.55 / radius):
            if not self.final:
                self.bank = PID(0.38, 0.008, 2.2, 40)
            self.final = True
        if self.final:
            dist = 150 - n
            bank = self.bank.update(-e, -ve)
        else:
            rho = hypot(x, y)
            dist = 750 + radius * (pi - angle)
            radial = (ve * x + vn * y) / rho
            bank = -degrees(atan2(gs**2, 9.81 * radius)) + self.bank.update(
                radius - rho, -radial
            )
        # Blend in a 22 m lead on the glide path before the flare.
        slope = (80 - 1.33) / (750 + pi * radius)
        target = 1.33 + (dist - clip((750 - dist) / 450, 0, 1) * 22) * slope
        sink = gs * slope
        # Schedule CAS from 70 to 60 kt. Use derivative on measurement.
        speed = 70 - clip((850 - dist) / 40, 0, 10) - cas
        power = 0.38 + self.speed.update(
            speed, 0 if self.last is None else (self.last - cas) / 2
        )
        self.last = cas
        # Approximate trim plus bank compensation and vertical PID correction.
        p = (
            4.3
            + 0.24 * (70 - cas)
            + 6 * (1 / cos(radians(bank)) - 1)
            - degrees(slope)
            + self.height.update(target - h, -sink - vu)
        )
        if self.final and h < 5.5:
            p = max(5.0, p + 1.3)
            power = 0.06
        return clip(p, -8, 12), clip(bank, -39, 39), clip(power, 0, 1), g
