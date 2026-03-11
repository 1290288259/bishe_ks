import os

import pymysql
from dotenv import load_dotenv

load_dotenv()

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

            # 只有医院当前历史上始终只有一把密钥时，才能安全回填旧数据的 key_id。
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
    except Exception as exc:
        print(f'Error: {exc}')
    finally:
        conn.close()


if __name__ == '__main__':
    print('Starting schema update...')
    main()
