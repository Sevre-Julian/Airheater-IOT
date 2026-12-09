import threading

from pymodbus.datastore import ModbusDeviceContext, ModbusSequentialDataBlock, ModbusServerContext
from pymodbus.server import StartTcpServer

FC_HOLDING, FC_INPUT = 3, 4
N_IR, N_HR = 10, 10

SP_MIN, SP_MAX = 20.0, 38.0  # maks oppnåelig ≈ Tenv + Kh·5 V ≈ 39 °C
MODE_AUTO, MODE_MANUAL = 1, 2


def _to_reg(value, scale):
    """Skaler og klem til 16-bit usignert register."""
    return int(min(max(round(value * scale), 0), 65535))


class ModbusInterface:
    def __init__(self, host="0.0.0.0", port=5020, setpoint=28.0):
        self._lock = threading.Lock()
        self._device = ModbusDeviceContext(
            ir=ModbusSequentialDataBlock(0, [0] * N_IR),
            hr=ModbusSequentialDataBlock(0, [0] * N_HR),
        )
        self._context = ModbusServerContext(devices=self._device, single=True)
        self.host, self.port = host, port
        self._device.setValues(FC_HOLDING, 0, [_to_reg(setpoint, 100), 0, MODE_AUTO])

    def start(self):
        """Starter Modbus TCP-serveren i en bakgrunnstråd."""
        t = threading.Thread(
            target=StartTcpServer,
            kwargs={"context": self._context, "address": (self.host, self.port)},
            daemon=True,
            name="modbus-server",
        )
        t.start()

    # --- kommandoer fra operatør / SCADA (holding registers) ---
    def read_commands(self):
        with self._lock:
            sp_raw, u_raw, mode = self._device.getValues(FC_HOLDING, 0, 3)
        setpoint = min(max(sp_raw / 100.0, SP_MIN), SP_MAX)
        u_manual = min(max(u_raw / 1000.0, 0.0), 5.0)
        mode = mode if mode in (MODE_AUTO, MODE_MANUAL) else MODE_AUTO
        return setpoint, u_manual, mode

    def write_commands(self, setpoint=None, u_manual=None, mode=None):
        """Brukes av lokal GUI for å endre kommandoer (samme kilde som eksterne klienter)."""
        with self._lock:
            if setpoint is not None:
                self._device.setValues(FC_HOLDING, 0, [_to_reg(min(max(setpoint, SP_MIN), SP_MAX), 100)])
            if u_manual is not None:
                self._device.setValues(FC_HOLDING, 1, [_to_reg(min(max(u_manual, 0.0), 5.0), 1000)])
            if mode is not None:
                self._device.setValues(FC_HOLDING, 2, [mode])

    # --- prosessdata (input registers) ---
    def publish(self, t_filtered, t_raw, u, setpoint, heartbeat, mode):
        values = [
            _to_reg(t_filtered, 100),
            _to_reg(t_raw, 100),
            _to_reg(u, 1000),
            _to_reg(setpoint, 100),
            heartbeat % 65536,
            mode,
        ]
        with self._lock:
            self._device.setValues(FC_INPUT, 0, values)
