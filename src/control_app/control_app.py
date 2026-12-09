"""
Kontrollapplikasjon for Air Heater – kjøres på Raspberry Pi 5.

Arkitektur:
    [Simulator (eller ekte I/O)] -> [Lavpassfilter] -> [PI-regulator] -> pådrag u
                                                   +-> [Modbus TCP-server] -> databaseapplikasjon

Tråder:
    * kontrollsløyfe  – fast samplingstid Ts (monotont ur, ingen drift)
    * modbus-server   – pymodbus, port 5020 (502 krever root)
    * hovedtråd       – Tkinter-GUI, eller enkel konsollogg med --nogui

Kjør:
    python control_app.py                # med GUI (Pi-skrivebord / VNC)
    python control_app.py --nogui        # hodeløst, f.eks. som systemd-tjeneste
    python control_app.py --kp 2.3 --ti 6.4 --setpoint 30
"""
import argparse
import logging
import threading
import time
from collections import deque
from dataclasses import dataclass

from airheater_model import AirHeaterModel
from lowpass_filter import LowPassFilter
from modbus_interface import MODE_AUTO, MODE_MANUAL, SP_MAX, SP_MIN, ModbusInterface
from pi_controller import PIController

log = logging.getLogger("control_app")


@dataclass
class Snapshot:
    t: float
    t_raw: float
    t_filt: float
    u: float
    setpoint: float
    mode: int


class ControlLoop(threading.Thread):
    """Fast-periode kontrollsløyfe. Prosessen kan byttes ut med ekte I/O som har
    samme grensesnitt: step(u) og measure()."""

    def __init__(self, process, controller, lpf, modbus, ts, history_len=3000):
        super().__init__(daemon=True, name="control-loop")
        self.process, self.controller, self.lpf, self.modbus = process, controller, lpf, modbus
        self.ts = ts
        self.history = deque(maxlen=history_len)   # for GUI-plott
        self.history_lock = threading.Lock()
        self._stop_event = threading.Event()
        self.overruns = 0

    def run(self):
        k = 0
        t0 = time.monotonic()
        next_t = t0
        while not self._stop_event.is_set():
            setpoint, u_manual, mode = self.modbus.read_commands()

            t_raw = self.process.measure()
            t_filt = self.lpf.update(t_raw)

            if mode == MODE_AUTO:
                u = self.controller.update(setpoint, t_filt)
            else:
                u = u_manual
                self.controller.integral = u  # bumpless overgang tilbake til auto

            self.process.step(u)
            self.modbus.publish(t_filt, t_raw, u, setpoint, k, mode)

            with self.history_lock:
                self.history.append(Snapshot(next_t - t0, t_raw, t_filt, u, setpoint, mode))

            k += 1
            next_t += self.ts
            sleep = next_t - time.monotonic()
            if sleep > 0:
                time.sleep(sleep)
            else:  # syklusen tok lenger enn Ts
                self.overruns += 1
                next_t = time.monotonic()

    def stop(self):
        self._stop_event.set()

    def latest(self):
        with self.history_lock:
            return self.history[-1] if self.history else None

    def copy_history(self):
        with self.history_lock:
            return list(self.history)


# ----------------------------------------------------------------------------- GUI
def run_gui(loop: ControlLoop, modbus: ModbusInterface, controller: PIController):
    import tkinter as tk
    from tkinter import ttk, messagebox

    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure

    root = tk.Tk()
    root.title("Air Heater – Kontrollapplikasjon (Raspberry Pi)")
    root.geometry("1000x650")

    # Venstre panel: verdier og innstillinger
    panel = ttk.Frame(root, padding=10)
    panel.pack(side=tk.LEFT, fill=tk.Y)

    vals = {name: tk.StringVar(value="–") for name in ("Tout (filtrert)", "Tout (rå)", "Pådrag u", "Setpunkt", "Modus")}
    ttk.Label(panel, text="Prosessverdier", font=("", 12, "bold")).pack(anchor="w")
    for name, var in vals.items():
        row = ttk.Frame(panel); row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text=name + ":", width=16).pack(side=tk.LEFT)
        ttk.Label(row, textvariable=var, width=12, font=("", 11, "bold")).pack(side=tk.LEFT)

    ttk.Separator(panel).pack(fill=tk.X, pady=10)
    ttk.Label(panel, text="Operatør", font=("", 12, "bold")).pack(anchor="w")

    def labeled_entry(text, initial):
        row = ttk.Frame(panel); row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text=text, width=16).pack(side=tk.LEFT)
        var = tk.StringVar(value=str(initial))
        ttk.Entry(row, textvariable=var, width=10).pack(side=tk.LEFT)
        return var

    sp0, _, _ = modbus.read_commands()
    sp_var = labeled_entry("Setpunkt [°C]", sp0)
    um_var = labeled_entry("Manuelt u [V]", 0.0)
    kp_var = labeled_entry("Kp", round(controller.kp, 3))
    ti_var = labeled_entry("Ti [s]", round(controller.ti, 3))
    mode_var = tk.IntVar(value=MODE_AUTO)
    ttk.Radiobutton(panel, text="Auto (PI)", variable=mode_var, value=MODE_AUTO).pack(anchor="w")
    ttk.Radiobutton(panel, text="Manuell", variable=mode_var, value=MODE_MANUAL).pack(anchor="w")

    def apply():
        try:
            sp, um = float(sp_var.get()), float(um_var.get())
            kp, ti = float(kp_var.get()), float(ti_var.get())
            if not SP_MIN <= sp <= SP_MAX or not 0 <= um <= 5 or kp <= 0 or ti <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ugyldig verdi", f"Setpunkt {SP_MIN:.0f}–{SP_MAX:.0f} °C, u 0–5 V, Kp > 0 og Ti > 0.")
            return
        modbus.write_commands(setpoint=sp, u_manual=um, mode=mode_var.get())
        controller.set_parameters(kp, ti)

    ttk.Button(panel, text="Bruk", command=apply).pack(fill=tk.X, pady=8)

    # Høyre: plott
    fig = Figure(figsize=(7, 6), dpi=90)
    ax1, ax2 = fig.add_subplot(211), fig.add_subplot(212)
    canvas = FigureCanvasTkAgg(fig, master=root)
    canvas.get_tk_widget().pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

    def refresh():
        s = loop.latest()
        if s:
            vals["Tout (filtrert)"].set(f"{s.t_filt:.2f} °C")
            vals["Tout (rå)"].set(f"{s.t_raw:.2f} °C")
            vals["Pådrag u"].set(f"{s.u:.2f} V")
            vals["Setpunkt"].set(f"{s.setpoint:.2f} °C")
            vals["Modus"].set("Auto" if s.mode == MODE_AUTO else "Manuell")
            h = loop.copy_history()[-1200:]  # siste 2 min ved Ts = 0.1 s
            t = [x.t for x in h]
            ax1.clear(); ax2.clear()
            ax1.plot(t, [x.t_raw for x in h], lw=0.6, alpha=0.5, label="Rå")
            ax1.plot(t, [x.t_filt for x in h], lw=1.5, label="Filtrert")
            ax1.plot(t, [x.setpoint for x in h], "r--", lw=1, label="Setpunkt")
            ax1.set_ylabel("°C"); ax1.legend(loc="lower right"); ax1.grid(alpha=0.3)
            ax2.plot(t, [x.u for x in h], lw=1.2)
            ax2.set_ylabel("u [V]"); ax2.set_xlabel("Tid [s]"); ax2.set_ylim(-0.2, 5.2); ax2.grid(alpha=0.3)
            canvas.draw_idle()
        root.after(500, refresh)

    refresh()
    root.protocol("WM_DELETE_WINDOW", lambda: (loop.stop(), root.destroy()))
    root.mainloop()


def run_console(loop: ControlLoop):
    try:
        while True:
            time.sleep(5)
            s = loop.latest()
            if s:
                log.info("Tout=%.2f °C (rå %.2f)  u=%.2f V  r=%.2f °C  overruns=%d",
                         s.t_filt, s.t_raw, s.u, s.setpoint, loop.overruns)
    except KeyboardInterrupt:
        loop.stop()


def main():
    p = argparse.ArgumentParser(description="Air Heater kontrollapplikasjon")
    p.add_argument("--ts", type=float, default=0.1, help="samplingstid [s]")
    p.add_argument("--kp", type=float, default=2.30, help="Kp (fra Ziegler–Nichols)")
    p.add_argument("--ti", type=float, default=6.44, help="Ti [s] (fra Ziegler–Nichols)")
    p.add_argument("--tf", type=float, default=0.5, help="filtertidskonstant [s]")
    p.add_argument("--setpoint", type=float, default=28.0)
    p.add_argument("--noise", type=float, default=0.1, help="simulert målestøy std [°C]")
    p.add_argument("--host", default="0.0.0.0", help="Modbus-adresse å lytte på")
    p.add_argument("--port", type=int, default=5020)
    p.add_argument("--nogui", action="store_true")
    a = p.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    process = AirHeaterModel(ts=a.ts, noise_std=a.noise)
    controller = PIController(kp=a.kp, ti=a.ti, ts=a.ts)
    lpf = LowPassFilter(tf=a.tf, ts=a.ts)
    modbus = ModbusInterface(host=a.host, port=a.port, setpoint=a.setpoint)
    modbus.start()
    log.info("Modbus TCP-server lytter på %s:%d", a.host, a.port)

    loop = ControlLoop(process, controller, lpf, modbus, a.ts)
    loop.start()

    if a.nogui:
        run_console(loop)
    else:
        run_gui(loop, modbus, controller)


if __name__ == "__main__":
    main()
