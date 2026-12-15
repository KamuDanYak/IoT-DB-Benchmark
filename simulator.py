import random
import uuid
from datetime import datetime, timedelta, timezone


def generate_readings(n, num_devices=50):
    """Membuat n data sensor IoT palsu (suhu dan kelembapan)."""
    start = datetime.now(timezone.utc)
    readings = []
    for i in range(n):
        ts = start + timedelta(seconds=i)
        readings.append({
            "id": str(uuid.uuid4()),
            "device_id": f"device-{random.randint(1, num_devices):03d}",
            "ts": ts.isoformat(),
            "temperature": round(random.uniform(20, 40), 2),
            "humidity": round(random.uniform(40, 90), 2),
        })
    return readings
