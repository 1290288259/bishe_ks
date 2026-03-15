from datetime import datetime
from decimal import Decimal

from sqlalchemy import text

from backend.app import app
from backend.models import db, EncryptedData, Hospital, KeyPair
from backend.service.Paillier import paillier_service

ENCRYPTED_FIELDS = [
    'cirrhosis',
    'age',
    'sex',
    'cholesterol',
    'triglyceride',
    'HDL',
    'LDL',
    'PathDiagNum',
    'BMI',
    'ALT',
    'AST',
    'glucose',
]
BATCH_SIZE = 50


def normalize_numeric(value):
    """将数据库中的 Decimal 等数值类型统一转成 float，便于 Paillier 加密。"""
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    return float(value)


with app.app_context():
    hospital = Hospital.query.filter_by(name='第一医院').first()
    if not hospital:
        raise ValueError('未找到第一医院，无法执行批量加密。')

    key_pair = KeyPair.query.filter_by(hospital_id=hospital.id, is_active=True).order_by(KeyPair.id.desc()).first()
    if not key_pair:
        raise ValueError('第一医院没有可用的活动密钥，无法执行批量加密。')

    hospital_id = hospital.id
    key_id = key_pair.id
    public_key_str = key_pair.public_key
    private_key_str = key_pair.private_key

    public_key = paillier_service.deserialize_public_key(public_key_str)
    plain_rows = db.session.execute(text('SELECT * FROM shuju ORDER BY id')).mappings().all()

    print(f'第一医院 hospital_id={hospital_id}, key_id={key_id}')
    print(f'shuju 明文记录数: {len(plain_rows)}')
    print(f'encrypt_shuju 重建前记录数: {EncryptedData.query.count()}')

    try:
        EncryptedData.query.delete()
        db.session.commit()

        inserted = 0
        batch = []

        for row in plain_rows:
            encrypted_payload = {}
            for field in ENCRYPTED_FIELDS:
                numeric_value = normalize_numeric(row[field])
                if numeric_value is None:
                    encrypted_payload[field] = None
                else:
                    encrypted_object = paillier_service.encrypt(numeric_value, public_key)
                    encrypted_payload[field] = paillier_service.serialize_encrypted_number(encrypted_object)

            batch.append(EncryptedData(
                id=row['id'],
                group_id=hospital_id,
                doctor_id=None,
                key_id=key_id,
                created_at=datetime.utcnow(),
                **encrypted_payload,
            ))

            if len(batch) >= BATCH_SIZE:
                db.session.add_all(batch)
                db.session.commit()
                inserted += len(batch)
                print(f'已导入 {inserted} / {len(plain_rows)} 条')
                batch.clear()
                db.session.remove()

        if batch:
            db.session.add_all(batch)
            db.session.commit()
            inserted += len(batch)
            print(f'已导入 {inserted} / {len(plain_rows)} 条')
            batch.clear()
            db.session.remove()

    except Exception:
        db.session.rollback()
        raise

    encrypt_count_after = EncryptedData.query.count()
    print(f'encrypt_shuju 重建后记录数: {encrypt_count_after}')

    sample_record = EncryptedData.query.order_by(EncryptedData.id.asc()).first()
    if sample_record:
        verify_public_key = paillier_service.deserialize_public_key(public_key_str)
        private_key = paillier_service.deserialize_private_key(private_key_str, verify_public_key)
        decrypted_sample = {}
        for field in ENCRYPTED_FIELDS:
            encrypted_text = getattr(sample_record, field)
            encrypted_object = paillier_service.deserialize_encrypted_number(encrypted_text, verify_public_key)
            decrypted_sample[field] = paillier_service.decrypt(encrypted_object, private_key)
        print('样本记录解密验证:', sample_record.id, decrypted_sample)
