import os
import sqlite3

from dotenv import load_dotenv

load_dotenv()

AVAILABLE = {
    "sqlite": "SQLite (lokal, untuk latihan)",
    "rds": "AWS RDS (PostgreSQL)",
    "cloudsql": "Google Cloud SQL (PostgreSQL)",
    "cosmos": "Azure Cosmos DB (NoSQL)",
}


class SQLiteBackend:
    """Database lokal supaya aplikasi bisa dites tanpa akun cloud."""

    def __init__(self):
        self.name = AVAILABLE["sqlite"]
        self.conn = sqlite3.connect("local_test.db", timeout=30)

    def setup(self):
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS sensor_readings ("
            "id TEXT PRIMARY KEY, device_id TEXT, ts TEXT, "
            "temperature REAL, humidity REAL)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_dev_ts ON sensor_readings(device_id, ts)"
        )
        self.conn.commit()

    def clear(self):
        self.conn.execute("DELETE FROM sensor_readings")
        self.conn.commit()

    def insert_batch(self, rows):
        self.conn.executemany(
            "INSERT INTO sensor_readings VALUES (?,?,?,?,?)",
            [(r["id"], r["device_id"], r["ts"], r["temperature"], r["humidity"]) for r in rows],
        )
        self.conn.commit()

    def read_latest(self, device_id, limit=10):
        return self.conn.execute(
            "SELECT * FROM sensor_readings WHERE device_id=? ORDER BY ts DESC LIMIT ?",
            (device_id, limit),
        ).fetchall()

    def aggregate_avg(self, device_id):
        return self.conn.execute(
            "SELECT AVG(temperature) FROM sensor_readings WHERE device_id=?",
            (device_id,),
        ).fetchone()

    def close(self):
        self.conn.close()


class PostgresBackend:
    """Dipakai untuk AWS RDS dan Google Cloud SQL (keduanya PostgreSQL)."""

    def __init__(self, key, prefix):
        import psycopg2

        self.name = AVAILABLE[key]
        self.conn = psycopg2.connect(
            host=os.getenv(f"{prefix}_HOST"),
            port=os.getenv(f"{prefix}_PORT", "5432"),
            dbname=os.getenv(f"{prefix}_DB", "postgres"),
            user=os.getenv(f"{prefix}_USER", "postgres"),
            password=os.getenv(f"{prefix}_PASSWORD"),
            sslmode="require",
            connect_timeout=10,
        )

    def setup(self):
        with self.conn.cursor() as cur:
            cur.execute(
                "CREATE TABLE IF NOT EXISTS sensor_readings ("
                "id TEXT PRIMARY KEY, device_id TEXT, ts TIMESTAMPTZ, "
                "temperature DOUBLE PRECISION, humidity DOUBLE PRECISION)"
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_dev_ts ON sensor_readings(device_id, ts DESC)"
            )
        self.conn.commit()

    def clear(self):
        with self.conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE sensor_readings")
        self.conn.commit()

    def insert_batch(self, rows):
        from psycopg2.extras import execute_values

        with self.conn.cursor() as cur:
            execute_values(
                cur,
                "INSERT INTO sensor_readings (id, device_id, ts, temperature, humidity) VALUES %s",
                [(r["id"], r["device_id"], r["ts"], r["temperature"], r["humidity"]) for r in rows],
            )
        self.conn.commit()

    def read_latest(self, device_id, limit=10):
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM sensor_readings WHERE device_id=%s ORDER BY ts DESC LIMIT %s",
                (device_id, limit),
            )
            return cur.fetchall()

    def aggregate_avg(self, device_id):
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT AVG(temperature) FROM sensor_readings WHERE device_id=%s",
                (device_id,),
            )
            return cur.fetchone()

    def close(self):
        self.conn.close()


class CosmosBackend:
    """Azure Cosmos DB (API NoSQL). Partition key = device_id."""

    DB_NAME = "iotdb"
    CONTAINER = "sensor_readings"

    def __init__(self):
        from azure.cosmos import CosmosClient

        self.name = AVAILABLE["cosmos"]
        self.client = CosmosClient(os.getenv("COSMOS_URL"), credential=os.getenv("COSMOS_KEY"))
        self.db = self.client.get_database_client(self.DB_NAME)
        self.container = self.db.get_container_client(self.CONTAINER)

    def setup(self):
        from azure.cosmos import PartitionKey

        self.db = self.client.create_database_if_not_exists(self.DB_NAME)
        self.container = self.db.create_container_if_not_exists(
            id=self.CONTAINER,
            partition_key=PartitionKey(path="/device_id"),
            offer_throughput=400,
        )

    def clear(self):
        # Hapus container lalu buat ulang supaya data bersih
        try:
            self.db.delete_container(self.CONTAINER)
        except Exception:
            pass
        self.setup()

    def insert_batch(self, rows):
        for r in rows:
            self.container.create_item(body=r)

    def read_latest(self, device_id, limit=10):
        query = f"SELECT TOP {int(limit)} * FROM c WHERE c.device_id=@d ORDER BY c.ts DESC"
        return list(
            self.container.query_items(
                query=query,
                parameters=[{"name": "@d", "value": device_id}],
                partition_key=device_id,
            )
        )

    def aggregate_avg(self, device_id):
        query = "SELECT VALUE AVG(c.temperature) FROM c WHERE c.device_id=@d"
        return list(
            self.container.query_items(
                query=query,
                parameters=[{"name": "@d", "value": device_id}],
                partition_key=device_id,
            )
        )

    def close(self):
        pass


def get_backend(key):
    if key == "sqlite":
        return SQLiteBackend()
    if key == "rds":
        return PostgresBackend("rds", "RDS")
    if key == "cloudsql":
        return PostgresBackend("cloudsql", "CLOUDSQL")
    if key == "cosmos":
        return CosmosBackend()
    raise ValueError(f"Backend tidak dikenal: {key}")
