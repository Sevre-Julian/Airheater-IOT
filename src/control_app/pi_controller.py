"""
Diskret PI-regulator implementert fra bunnen av.

Kontinuerlig:  u(t) = Kp*e(t) + (Kp/Ti) ∫ e dτ
Diskret (Euler bakover på integralet):
    I[k] = I[k-1] + (Kp*Ts/Ti) * e[k]
    u[k] = Kp*e[k] + I[k]

Anti-windup: integralet oppdateres ikke når pådraget er i metning og feilen
ville drevet det videre inn i metningen (betinget integrasjon).
"""


class PIController:
    def __init__(self, kp, ti, ts, u_min=0.0, u_max=5.0):
        if ti <= 0 or ts <= 0:
            raise ValueError("Ti og Ts må være positive")
        self.kp, self.ti, self.ts = kp, ti, ts
        self.u_min, self.u_max = u_min, u_max
        self.integral = 0.0

    def update(self, setpoint, measurement):
        e = setpoint - measurement
        candidate = self.integral + self.kp * self.ts / self.ti * e
        u_unsat = self.kp * e + candidate
        u = min(max(u_unsat, self.u_min), self.u_max)
        # Betinget integrasjon: integrer bare hvis vi ikke er i metning i "feil" retning
        saturated_high = u_unsat > self.u_max and e > 0
        saturated_low = u_unsat < self.u_min and e < 0
        if not (saturated_high or saturated_low):
            self.integral = candidate
        return u

    def set_parameters(self, kp, ti):
        """Endre parametre uten rykk (bumpless): integralet beholdes."""
        if ti <= 0:
            raise ValueError("Ti må være positiv")
        self.kp, self.ti = kp, ti

    def reset(self):
        self.integral = 0.0
