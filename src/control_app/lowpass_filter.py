"""
Første ordens lavpassfilter (diskret).

Kontinuerlig:  Tf * dy/dt + y = x
Diskret (Euler bakover):
    y[k] = (1 - a) * y[k-1] + a * x[k],   a = Ts / (Tf + Ts)

Valg av Tf: stor nok til å dempe støy, men liten i forhold til prosessens
tidskonstant (θt ≈ 22 s) slik at filteret ikke gir merkbar ekstra fasedreining.
Tf ≈ 5·Ts er et vanlig utgangspunkt.
"""


class LowPassFilter:
    def __init__(self, tf, ts):
        if tf < 0 or ts <= 0:
            raise ValueError("Tf ≥ 0 og Ts > 0 kreves")
        self.a = ts / (tf + ts)
        self.y = None

    def update(self, x):
        if self.y is None:  # initier med første måling for å unngå transient
            self.y = x
        else:
            self.y = (1 - self.a) * self.y + self.a * x
        return self.y
