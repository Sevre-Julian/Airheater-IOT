"""
Frekvensrespons, stabilitetsanalyse og Ziegler–Nichols (frekvensresponsmetoden)
for Air Heater-modellen.

Modell (1. ordens + tidsforsinkelse):
    θt * dTout/dt = -Tout + Kh * u(t - θd) + Tenv

Overføringsfunksjon fra u til Tout (avvik fra Tenv):
    H(s) = Kh * e^(-θd s) / (θt s + 1)

Skriptet:
  1. Finner fasekryssfrekvensen ω180 der ∠H(jω) = -180°.
  2. Beregner kritisk forsterkning Ku = 1/|H(jω180)| og periode Pu = 2π/ω180.
  3. Beregner PI-parametre etter Ziegler–Nichols: Kp = 0.45 Ku, Ti = Pu / 1.2.
  4. Beregner forsterknings-/fasemargin for sløyfen L = Hc*H med valgt PI.
  5. Plotter Bode-diagram for H og L, og lagrer figurene som PNG.

Forsinkelsen behandles eksakt (e^{-jωθd}), ikke med Padé-tilnærming.

Kjør:  python frekvensanalyse_zn.py
"""
import numpy as np
from scipy.optimize import brentq
import matplotlib

matplotlib.use("Agg")  # lagre til fil, ingen skjerm nødvendig (fungerer også over SSH på Pi)
import matplotlib.pyplot as plt

# --- Modellparametre (typiske verdier for Air Heater, juster etter egen identifikasjon) ---
KH = 3.5        # [°C/V]  prosessforsterkning
THETA_T = 22.0  # [s]     tidskonstant
THETA_D = 2.0   # [s]     tidsforsinkelse


def H(w):
    """Prosessens frekvensrespons H(jω)."""
    s = 1j * w
    return KH * np.exp(-THETA_D * s) / (THETA_T * s + 1)


def Hc(w, kp, ti):
    """PI-regulatorens frekvensrespons Hc(jω) = Kp (1 + 1/(Ti s))."""
    s = 1j * w
    return kp * (1 + 1 / (ti * s))


def phase_unwrapped(w):
    """Analytisk fase for H (unngår wrap-problemer): -atan(ωθt) - ωθd."""
    return -np.arctan(w * THETA_T) - w * THETA_D


def ziegler_nichols():
    # Fasekryssfrekvens: ∠H(jω) + π = 0
    w180 = brentq(lambda w: phase_unwrapped(w) + np.pi, 1e-3, 10.0)
    ku = 1 / abs(H(w180))
    pu = 2 * np.pi / w180
    kp = 0.45 * ku
    ti = pu / 1.2
    return w180, ku, pu, kp, ti


def loop_margins(kp, ti):
    """Forsterkningsmargin (GM), fasemargin (PM) og tilhørende frekvenser for L = Hc*H."""
    w = np.logspace(-4, 1, 200000)
    L = Hc(w, kp, ti) * H(w)
    mag = np.abs(L)
    # fase uten wrap: PI-fase + prosessfase
    ph = np.angle(Hc(w, kp, ti)) + phase_unwrapped(w)

    i_c = np.where(np.diff(np.sign(mag - 1)))[0][0]          # |L| = 1
    i_180 = np.where(np.diff(np.sign(ph + np.pi)))[0][0]      # ∠L = -180°
    wc, w180 = w[i_c], w[i_180]
    pm = np.degrees(ph[i_c] + np.pi)
    gm = 1 / mag[i_180]
    return gm, pm, wc, w180


def bode_plot(kp, ti, filename):
    w = np.logspace(-3, 1, 2000)
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(8, 7))
    for label, resp, ph in [
        ("Prosess H(s)", H(w), phase_unwrapped(w)),
        ("Sløyfe L(s) = Hc·H", Hc(w, kp, ti) * H(w), np.angle(Hc(w, kp, ti)) + phase_unwrapped(w)),
    ]:
        ax1.semilogx(w, 20 * np.log10(np.abs(resp)), label=label)
        ax2.semilogx(w, np.degrees(ph), label=label)
    ax1.axhline(0, color="k", lw=0.7, ls="--")
    ax2.axhline(-180, color="k", lw=0.7, ls="--")
    ax2.set_ylim(-540, 0)
    ax1.set_ylabel("Amplitude [dB]")
    ax2.set_ylabel("Fase [°]")
    ax2.set_xlabel("Frekvens ω [rad/s]")
    ax1.set_title("Bode-diagram – Air Heater")
    for ax in (ax1, ax2):
        ax.grid(True, which="both", alpha=0.3)
        ax.legend()
    fig.tight_layout()
    fig.savefig(filename, dpi=120)
    plt.close(fig)


def step_test(kp, ti, filename, ts=0.1, t_end=100.0, r=28.0, tenv=21.5):
    """Lukket-sløyfe-simulering (diskret, samme algoritmer som kontrollapplikasjonen)."""
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "2_kontrollapp_pi"))
    from airheater_model import AirHeaterModel
    from pi_controller import PIController

    plant = AirHeaterModel(ts=ts, kh=KH, theta_t=THETA_T, theta_d=THETA_D, tenv=tenv, noise_std=0.0)
    pi = PIController(kp=kp, ti=ti, ts=ts)
    n = int(t_end / ts)
    t = np.arange(n) * ts
    y = np.zeros(n)
    u = np.zeros(n)
    for k in range(n):
        y[k] = plant.temperature
        u[k] = pi.update(r, y[k])
        plant.step(u[k])
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(8, 6))
    ax1.plot(t, y, label="Tout")
    ax1.axhline(r, color="r", ls="--", label="Setpunkt r")
    ax1.set_ylabel("Temperatur [°C]")
    ax1.legend(); ax1.grid(alpha=0.3)
    ax2.plot(t, u, label="u")
    ax2.set_ylabel("Pådrag u [V]"); ax2.set_xlabel("Tid [s]")
    ax2.grid(alpha=0.3)
    ax1.set_title(f"Lukket sløyfe, Kp={kp:.2f}, Ti={ti:.2f} s")
    fig.tight_layout(); fig.savefig(filename, dpi=120); plt.close(fig)
    overshoot = (y.max() - r) / (r - tenv) * 100
    return overshoot


if __name__ == "__main__":
    w180, ku, pu, kp, ti = ziegler_nichols()
    print("=== Ziegler–Nichols frekvensresponsmetode ===")
    print(f"ω180 = {w180:.4f} rad/s")
    print(f"Ku   = {ku:.3f}")
    print(f"Pu   = {pu:.3f} s")
    print(f"PI:  Kp = 0.45·Ku = {kp:.3f},  Ti = Pu/1.2 = {ti:.3f} s")

    gm, pm, wc, w180L = loop_margins(kp, ti)
    print("\n=== Stabilitetsmarginer med ZN-PI ===")
    print(f"Forsterkningsmargin GM = {gm:.2f} ({20*np.log10(gm):.1f} dB) ved ω180 = {w180L:.4f} rad/s")
    print(f"Fasemargin          PM = {pm:.1f}° ved ωc = {wc:.4f} rad/s")
    print("Tommelfingerregel: GM ≈ 2–4 (6–12 dB) og PM ≈ 30–60° gir et robust system.")

    bode_plot(kp, ti, "bode_airheater.png")
    os_pct = step_test(kp, ti, "sprangrespons_zn.png")
    print(f"\nSimulert oversving med ZN-PI: {os_pct:.1f} %")
    print("Figurer lagret: bode_airheater.png, sprangrespons_zn.png")
