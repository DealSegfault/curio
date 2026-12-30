"""Read-only connection experiment: idle vs periodic status poll."""
import argparse
import json
import re
import statistics
import time
from datetime import datetime
from pathlib import Path
import serial
from serial.tools import list_ports

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",default="COM6")
    p.add_argument("--rfcomm",default=None,metavar="BLUETOOTH_ADDRESS",
                   help="experimental direct Windows SPP connection, instead of COM")
    p.add_argument("--duration",type=int,default=40)
    p.add_argument("--interval",type=float,default=2)
    p.add_argument("--output",default="bluetooth-measurements.json")
    args=p.parse_args()
    if not (10<=args.duration<=300 and .5<=args.interval<=10):p.error("duration 10-300 s, interval 0.5-10 s")
    if not args.rfcomm and not any(x.device==args.port and "BTHENUM" in x.hwid.upper() and "000000000000_" not in x.hwid.upper() for x in list_ports.comports()):p.error("select an outgoing Bluetooth COM port")
    s=None; results=[]
    def log(**row):
        row["time"]=datetime.now().astimezone().isoformat(timespec="milliseconds")
        row["transport"]="rfcomm" if args.rfcomm else "com"
        results.append(row)
        Path(args.output).write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding="utf-8")
        print(json.dumps(row,ensure_ascii=True),flush=True)
    def query(phase,command,expected):
        start=time.monotonic(); replies=[]
        try:
            s.write(command);s.flush()
            # Report every frame, including stale responses. No hidden retries.
            for _ in range(3):
                raw=s.read_until(b"\x03",256);replies.append(raw.hex(" "))
                if not raw.endswith(b"\x03"):break
                if expected.fullmatch(raw[:-1].strip()):
                    log(phase=phase,ok=True,latency_ms=round((time.monotonic()-start)*1000,1),replies=replies);return True
            log(phase=phase,ok=False,latency_ms=round((time.monotonic()-start)*1000,1),replies=replies)
        except Exception as e:log(phase=phase,ok=False,error=str(e))
        return False
    firmware=re.compile(rb"CURIO\s*2\s+V[0-9.]+",re.I);status=re.compile(rb"\d+")
    def connect():
        nonlocal s
        for attempt in range(1 if args.rfcomm else 3):
            start=time.monotonic()
            try:
                if args.rfcomm:
                    from rfcomm import RFCOMM
                    s=RFCOMM(args.rfcomm,timeout=3)
                else:
                    s=serial.Serial(args.port,115200,timeout=3,write_timeout=3)
                time.sleep(.3);s.reset_input_buffer()
                log(phase="open",transport="rfcomm" if args.rfcomm else "com",attempt=attempt+1,ok=True,latency_ms=round((time.monotonic()-start)*1000,1))
                if query("identity",b"FG\x03",firmware):return True
            except Exception as e:log(phase="open",attempt=attempt+1,ok=False,error=str(e))
            if s:s.close();s=None
            time.sleep(2)
        return False
    try:
        if not connect():return 2
        if not query("baseline",b"\x1b\x05",status):return 2
        log(phase="idle_start",seconds=args.duration)
        time.sleep(args.duration)
        if not query("after_idle",b"\x1b\x05",status):
            s.close();s=None
            if not connect():return 2
        log(phase="heartbeat_start",seconds=args.duration,interval=args.interval)
        end=time.monotonic()+args.duration
        while time.monotonic()<end:
            started=time.monotonic();query("heartbeat",b"\x1b\x05",status)
            time.sleep(max(0,min(args.interval-(time.monotonic()-started),end-time.monotonic())))
        rows=[r for r in results if r["phase"]=="heartbeat"]
        good=[r["latency_ms"] for r in rows if r.get("ok")]
        log(phase="summary",heartbeat_success=len(good),heartbeat_total=len(rows),median_ms=statistics.median(good) if good else None)
        return 0
    finally:
        if s:s.close()
        Path(args.output).write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding="utf-8")

if __name__=="__main__":raise SystemExit(main())
