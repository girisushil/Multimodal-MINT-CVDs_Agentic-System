import os
import time
import psycopg2
import numpy as np
from minio import Minio
from minio.error import S3Error
from dotenv import load_dotenv
import io

load_dotenv()


def get_db_connection():
    return psycopg2.connect(
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host="timescaledb",  # service name from docker-compose
        port=5432,
    )


def test_database_connection_and_extensions():
    print("\n[1] Testing Database & Extensions...")
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        # Check Extensions
        cur.execute("SELECT extname FROM pg_extension;")
        # Flatten list of tuples: [('plpgsql',), ('timescaledb',), ...] -> ['plpgsql', 'timescaledb', ...]
        extensions = [row[0] for row in cur.fetchall()]

        if "timescaledb" in extensions and "vector" in extensions:
            print(f"✅ Success: Extensions active. Found: {extensions}")
        else:
            print(f"❌ Failure: Missing extensions. Found: {extensions}")

        cur.close()
        conn.close()
    except Exception as e:
        print(f"❌ Critical Database Error: {e}")


def test_minio_connection():
    print("\n[2] Testing MinIO Object Storage...")
    client = Minio(
        "minio:9000",
        access_key=os.getenv("MINIO_ROOT_USER"),
        secret_key=os.getenv("MINIO_ROOT_PASSWORD"),
        secure=False,
    )

    bucket_name = os.getenv("MINIO_BUCKET_NAME", "medical-raw-data")

    try:
        if not client.bucket_exists(bucket_name):
            client.make_bucket(bucket_name)
            print(f"✅ Created bucket: {bucket_name}")
        else:
            print(f"✅ Bucket exists: {bucket_name}")

        data = "Dummy ECG content".encode("utf-8")
        client.put_object(
            bucket_name, "test_file.txt", io.BytesIO(data), len(data)
        )
        print("✅ Success: Wrote file to MinIO.")

    except S3Error as e:
        print(f"❌ MinIO Error: {e}")


def list_to_pgvector(vec):
    """
    Convert a Python list of floats into pgvector text format: '[0.1,0.2,0.3,...]'.
    """
    return "[" + ",".join(str(float(x)) for x in vec) + "]"


def test_vector_operations():
    print("\n[3] Testing Vector Operations...")
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        # Create a dummy patient
        cur.execute(
            """
            INSERT INTO patients (mrn, fhir_data) 
            VALUES ('TEST_001', '{"resourceType": "Patient"}')
            ON CONFLICT (mrn) DO UPDATE SET fhir_data = EXCLUDED.fhir_data
            RETURNING patient_id;
        """
        )

        # fetchone() returns a tuple like: ('uuid-here',)
        result = cur.fetchone()
        patient_id = result[0]  # Extract UUID from tuple
        print(f"   Patient ID created: {patient_id}")

        # Create dummy embedding as a pgvector string
        dummy_vector = np.random.rand(384).tolist()
        dummy_vector_str = list_to_pgvector(dummy_vector)

        # Insert Vector (embedding column should be type vector(384))
        cur.execute(
            """
            INSERT INTO medical_documents (patient_id, content, embedding, doc_type)
            VALUES (%s, 'Test Medical Note', %s::vector, 'Test');
        """,
            (patient_id, dummy_vector_str),
        )

        # Search Vector using the same dummy vector
        cur.execute(
            """
            SELECT content FROM medical_documents 
            ORDER BY embedding <-> %s::vector
            LIMIT 1;
        """,
            (dummy_vector_str,),
        )

        result = cur.fetchone()
        if result and result[0] == "Test Medical Note":
            print("✅ Success: Vector storage and retrieval operational.")
        else:
            print(f"❌ Vector search returned unexpected result: {result}")

        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"❌ Vector Error: {e}")


if __name__ == "__main__":
    print("Waiting for services to initialize...")
    time.sleep(2)
    test_database_connection_and_extensions()
    test_minio_connection()
    test_vector_operations()
