import os
from pathlib import Path

import pymysql
from dotenv import load_dotenv


def ensure_column(cursor, table_name, column_name, column_definition):
    cursor.execute(f"SHOW COLUMNS FROM {table_name} LIKE %s", (column_name,))
    if cursor.fetchone() is None:
        print(f"Adding '{column_name}' column to {table_name}...")
        cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}")
    else:
        print(f"'{table_name}.{column_name}' column already exists.")

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', '123456')
DB_NAME = os.getenv('DB_NAME', 'bishe_ks')


def main():
    conn = pymysql.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        autocommit=True,
        cursorclass=pymysql.cursors.DictCursor,
    )

    try:
        with conn.cursor() as cursor:
            cursor.execute('DESCRIBE encrypt_shuju')
            columns = [column['Field'] for column in cursor.fetchall()]

            if 'doctor_id' not in columns:
                print("Adding 'doctor_id' column...")
                cursor.execute('ALTER TABLE encrypt_shuju ADD COLUMN doctor_id INT DEFAULT NULL')
            else:
                print("'doctor_id' column already exists.")

            if 'created_at' not in columns:
                print("Adding 'created_at' column...")
                cursor.execute('ALTER TABLE encrypt_shuju ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP')
            else:
                print("'created_at' column already exists.")

            if 'key_id' not in columns:
                print("Adding 'key_id' column...")
                cursor.execute('ALTER TABLE encrypt_shuju ADD COLUMN key_id INT DEFAULT NULL')
            else:
                print("'key_id' column already exists.")

            cursor.execute(
                """
                UPDATE encrypt_shuju AS data_record
                JOIN (
                    SELECT hospital_id, MIN(id) AS key_id
                    FROM key_pair
                    GROUP BY hospital_id
                    HAVING COUNT(*) = 1
                ) AS single_key_hospital
                    ON data_record.group_id = single_key_hospital.hospital_id
                SET data_record.key_id = single_key_hospital.key_id
                WHERE data_record.key_id IS NULL
                """
            )
            print('Backfilled key_id for hospitals that only have one key pair.')

            print('Ensuring statistics result tables exist...')
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS hospital_comparison_stat (
                    id INT PRIMARY KEY AUTO_INCREMENT,
                    hospital_id INT NOT NULL UNIQUE,
                    record_count INT DEFAULT 0,
                    doctor_count INT DEFAULT 0,
                    avg_age DOUBLE DEFAULT NULL,
                    avg_bmi DOUBLE DEFAULT NULL,
                    age_encrypted_sum_payload LONGTEXT DEFAULT NULL,
                    bmi_encrypted_sum_payload LONGTEXT DEFAULT NULL,
                    calculated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            ensure_column(cursor, 'hospital_comparison_stat', 'age_encrypted_sum_payload', 'LONGTEXT DEFAULT NULL')
            ensure_column(cursor, 'hospital_comparison_stat', 'bmi_encrypted_sum_payload', 'LONGTEXT DEFAULT NULL')

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS metric_average_stat (
                    id INT PRIMARY KEY AUTO_INCREMENT,
                    hospital_id INT NOT NULL,
                    field_name VARCHAR(50) NOT NULL,
                    field_label VARCHAR(100) NOT NULL,
                    sample_count INT DEFAULT 0,
                    plaintext_average DOUBLE DEFAULT NULL,
                    homomorphic_average DOUBLE DEFAULT NULL,
                    difference DOUBLE DEFAULT NULL,
                    encrypted_sum_payload LONGTEXT DEFAULT NULL,
                    calculated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_metric_average_stat_hospital_id (hospital_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            ensure_column(cursor, 'metric_average_stat', 'encrypted_sum_payload', 'LONGTEXT DEFAULT NULL')

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS age_metric_trend_stat (
                    id INT PRIMARY KEY AUTO_INCREMENT,
                    hospital_id INT NOT NULL,
                    field_name VARCHAR(50) NOT NULL,
                    field_label VARCHAR(100) NOT NULL,
                    bucket_label VARCHAR(20) NOT NULL,
                    sort_order INT NOT NULL,
                    record_count INT DEFAULT 0,
                    metric_average DOUBLE DEFAULT NULL,
                    encrypted_sum_payload LONGTEXT DEFAULT NULL,
                    calculated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_age_metric_trend_stat_hospital_id (hospital_id),
                    INDEX idx_age_metric_trend_stat_field_name (field_name)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            ensure_column(cursor, 'age_metric_trend_stat', 'encrypted_sum_payload', 'LONGTEXT DEFAULT NULL')
            cursor.execute('DROP TABLE IF EXISTS age_trend_stat')
            print('Dropped deprecated table age_trend_stat.')
            print('Statistics result tables are ready.')
    except Exception as exc:
        print(f'Error: {exc}')
    finally:
        conn.close()


if __name__ == '__main__':
    print('Starting schema update...')
    main()
