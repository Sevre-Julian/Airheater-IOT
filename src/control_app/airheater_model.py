"""
Diskret simulator for Air Heater.

Kontinuerlig modell:
    θt * dTout/dt = -Tout + Kh * u(t - θd) + Tenv

Diskretisert med Euler forover (Ts << θt, så metoden er stabil og nøyaktig nok):
    Tout[k+1] = Tout[k] + (Ts/θt) * ( -Tout[k] + Kh * u[k - Nd] + Tenv ),   Nd = round(θd / Ts)

Tidsforsinkelsen realiseres med en FIFO-buffer av lengde Nd.
Valgfri målestøy (gaussisk) legges på den målte verdien for å kunne teste lavpassfilteret.
"""
from collections import deque
import random


class AirHeaterModel:
    U_MIN, U_MAX = 0.0, 5.0  # pådrag [V]

    def __init__(self, ts=0.1, kh=3.5, theta_t=22.0, theta_d=2.0, tenv=21.5, noise_std=0.1):
        if ts <= 0 or ts > theta_t / 5:
            raise ValueError("Ts må være > 0 og vesentlig mindre enn θt for Euler-diskretisering")
        self.ts = ts
        self.kh = kh
        self.theta_t = theta_t
        self.tenv = tenv
        self.noise_std = noise_std
        nd = max(1, round(theta_d / ts))
        self._delay = deque([0.0] * nd, maxlen=nd)  # u-historikk for tidsforsinkelsen
        self.temperature = tenv                     # tilstand (sann temperatur)

    def step(self, u):
        """Simulerer ett tidssteg med pådrag u [V] og returnerer ny sann temperatur."""
        u = min(max(u, self.U_MIN), self.U_MAX)
        u_delayed = self._delay[0]
        self._delay.append(u)
        self.temperature += (self.ts / self.theta_t) * (-self.temperature + self.kh * u_delayed + self.tenv)
        return self.temperature

    def measure(self):
        """Simulert sensoravlesning (sann verdi + målestøy)."""
        return self.temperature + random.gauss(0.0, self.noise_std)
