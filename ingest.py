import os, sys, json
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

client = InfluxDBClient(
    url=os.environ['INFLUX_URL'],
    token=os.environ['INFLUX_TOKEN'],
    org=os.environ['INFLUX_ORG']
)
write_api = client.write_api(write_options=SYNCHRONOUS)

ENDPOINT_TYPES = {
    "0x5b": "water",
    "0x9c": "water",
    "0xfc": "gas",
    "0x04": "electric",
    "0x05": "electric",
}

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        data = json.loads(line)
        msg  = data.get('Message', {})

        eid    = msg.get('EndpointID') or msg.get('ID')
        cons   = msg.get('Consumption')
        etype  = msg.get('EndpointType')
        tamper = msg.get('Tamper', 0)
        proto  = msg.get('ProtocolID', 0)
        msg_type = data.get('Type', 'unknown')

        if eid is None or cons is None:
            continue

        # normalize EndpointType to lowercase hex
        if isinstance(etype, int):
            etype_hex = hex(etype).lower()
            utility_type = ENDPOINT_TYPES.get(etype_hex, f"unknown_{etype_hex}")
        elif etype is None:
            # SCM packets have no EndpointType — infer from msg_type
            etype_hex = "none"
            utility_type = "gas" if str(msg_type) == "SCM" else "unknown"
        else:
            etype_hex = str(etype).lower()
            utility_type = ENDPOINT_TYPES.get(etype_hex, f"unknown_{etype_hex}")

        point = (
            Point("utility_meter")
            .tag("meter_id", str(eid))
            .tag("endpoint_type", etype_hex)
            .tag("utility_type", utility_type)
            .tag("msg_type", str(msg_type))
            .tag("protocol_id", str(proto))
            .field("consumption", int(cons))
            .field("tamper", int(tamper) if isinstance(tamper, int) else 0)
        )

        write_api.write(bucket=os.environ['INFLUX_BUCKET'], record=point)
        print(f"[{utility_type}] Meter {eid} ({etype_hex}): {cons} tamper={tamper}")

    except Exception as e:
        print(f"Error: {e} | Line: {line}")