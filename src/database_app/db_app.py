"""
Databaseapplikasjon: henter data fra kontrollapplikasjonen(e) via Modbus TCP
og lagrer dem i Azure SQL Database (eller lokal SQL Server under utvikling).

Sikkerhet:
  * Tilkoblingsstrengen leses fra miljøvariabelen AIRHEATER_SQL_CONN – aldri i kildekoden.
  * Databasebrukeren (airheater_writer) har kun EXECUTE på dbo.SaveMeasurement.
  * All databasekommunikasjon er parametrisert (ingen strengsammensetting) -> beskytter mot SQL-injeksjon.
  * Encrypt=yes / TrustServerCertificate=no -> TLS til Azure SQL.
  * Modbus-klienten leser kun (FC4); den skriver aldri kommandoer til prosessen.

Robusthet:
  * Hvis databasen er utilgjengelig, bufres målinger lokalt (begrenset kø) og sendes senere.
  * Heartbeat-registeret overvåkes; uendret heartbeat => kontrollapplikasjonen har stoppet.

Kjør:
  # Windows PowerShell (én gang per terminal):
  $env:AIRHEATER_SQL_CONN = "Driver={ODBC Driver 18 for SQL Server};Server=tcp:<server>.database.windows.net,1433;Database=<db>;Uid=airheater_writer;Pwd=<passord>;Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
  python db_app.py --pi-host 192.168.1.50

  # Test uten database (skriver kun til konsoll):
  python db_app.py --pi-host 192.168.1.50 --sink console
"""
import argparse
import logging
import os
import time
from collections import deque
from datetime import datetime, timezone

from pymodbus.client import ModbusTcpClient

log = logging.getLogger("db_app")

N_REGS = 6  # IR0..IR5, se registerkart i modbus_interface.py


def decode(regs):
    return {
        "temperature_filtered": regs[0] / 100.0,
        "temperature_raw": regs[1] / 100.0,
        "control_signal": regs[2] / 1000.0,
        "setpoint": regs[3] / 100.0,
        "heartbeat": regs[4],
        "mode": regs[5],
    }


class ModbusSource:
    def __init__(self, host, port, device_id=1):
        self.client = ModbusTcpClient(host, port=port, timeout=3)
        self.device_id = device_id

    def read(self):
        if not self.client.connected and not self.client.connect():
            raise ConnectionError("Får ikke kontakt med Modbus-serveren")
        rr = self.client.read_input_registers(0, count=N_REGS, device_id=self.device_id)
        if rr.isError():
            raise IOError(f"Modbus-feil: {rr}")
        return decode(rr.registers)


class SqlSink:
    """Skriver til SQL Server/Azure SQL via lagret prosedyre med parametre."""

    SQL = "{CALL dbo.SaveMeasurement (?, ?, ?, ?, ?, ?, ?)}"

    def __init__(self, conn_str):
        import pyodbc  # importeres her slik at --sink console fungerer uten ODBC-driver
        self._pyodbc = pyodbc
        self.conn_str = conn_str
        self.conn = None

    def _connect(self):
        if self.conn is None:
            self.conn = self._pyodbc.connect(self.conn_str, autocommit=True)
            log.info("Tilkoblet database")

    def write(self, process_name, ts, m):
        try:
            self._connect()
            with self.conn.cursor() as cur:
                cur.execute(self.SQL, (process_name, ts, m["temperature_filtered"], m["temperature_raw"],
                                       m["control_signal"], m["setpoint"], m["mode"]))
        except self._pyodbc.Error:
            self.conn = None  # tving ny tilkobling neste gang
            raise


class ConsoleSink:
    def write(self, process_name, ts, m):
        print(f"{ts.isoformat()} {process_name}: Tout={m['temperature_filtered']:.2f} °C "
              f"u={m['control_signal']:.3f} V r={m['setpoint']:.2f} °C mode={m['mode']}")


def main():
    p = argparse.ArgumentParser(description="Air Heater databaseapplikasjon (Modbus TCP -> SQL)")
    p.add_argument("--pi-host", required=True, help="IP/vertsnavn til Raspberry Pi")
    p.add_argument("--pi-port", type=int, default=5020)
    p.add_argument("--process-name", default="AirHeater-PI5-01")
    p.add_argument("--interval", type=float, default=1.0, help="loggeintervall [s]")
    p.add_argument("--sink", choices=["sql", "console"], default="sql")
    p.add_argument("--buffer", type=int, default=10000, help="maks antall bufrede målinger")
    a = p.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    source = ModbusSource(a.pi_host, a.pi_port)
    if a.sink == "sql":
        conn_str = os.environ.get("AIRHEATER_SQL_CONN")
        if not conn_str:
            raise SystemExit("Sett miljøvariabelen AIRHEATER_SQL_CONN (se toppen av filen).")
        sink = SqlSink(conn_str)
    else:
        sink = ConsoleSink()

    pending = deque(maxlen=a.buffer)  # eldste målinger forkastes hvis bufferet blir fullt
    last_hb, stale_count = None, 0
    next_t = time.monotonic()

    while True:
        try:
            m = source.read()
            if m["heartbeat"] == last_hb:
                stale_count += 1
                if stale_count == 3:
                    log.warning("Heartbeat står stille – kontrollapplikasjonen svarer ikke som forventet")
            else:
                stale_count = 0
                pending.append((datetime.now(timezone.utc).replace(tzinfo=None), m))
            last_hb = m["heartbeat"]
        except Exception as e:  # noqa: BLE001 – logg og prøv igjen, appen skal ikke dø
            log.warning("Lesing fra Pi feilet: %s", e)

        # Tøm bufferet (eldste først)
        while pending:
            ts, m = pending[0]
            try:
                sink.write(a.process_name, ts, m)
                pending.popleft()
            except Exception as e:  # noqa: BLE001
                log.warning("Skriving til database feilet (%d i buffer): %s", len(pending), e)
                break

        next_t += a.interval
        time.sleep(max(0.0, next_t - time.monotonic()))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
