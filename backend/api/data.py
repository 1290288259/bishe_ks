import math

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.models import db, Doctor, EncryptedData, Hospital, KeyPair, User
from backend.service.Paillier import paillier_service

data_bp = Blueprint('data', __name__)

# 统一维护加密字段，避免新增、修改、解密三条链路字段不一致。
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

# 老数据补 key_id 时只能靠历史密钥推断，这里做一个宽松的业务范围校验，
# 用来排除“私钥不匹配但硬解密后得到的巨大脏值”。
FIELD_VALUE_HINTS = {
    'cirrhosis': (-10, 10),
    'age': (0, 150),
    'sex': (-10, 10),
    'cholesterol': (0, 100000),
    'triglyceride': (0, 100000),
    'HDL': (0, 100000),
    'LDL': (0, 100000),
    'PathDiagNum': (0, 100000000),
    'BMI': (0, 500),
    'ALT': (0, 100000),
    'AST': (0, 100000),
    'glucose': (0, 100000),
}


def _get_current_user():
    current_user_id = get_jwt_identity()
    return User.query.get(current_user_id)


def _check_record_permission(current_user, record):
    """
    统一处理数据记录的访问权限校验。
    """
    if current_user.role == 'doctor':
        if not current_user.doctor_profile or record.doctor_id != current_user.doctor_profile.id:
            return jsonify({'error': 'Permission denied'}), 403
    elif current_user.role == 'hospital':
        if not current_user.hospital_profile or record.group_id != current_user.hospital_profile.id:
            return jsonify({'error': 'Permission denied'}), 403
    return None


def _get_active_key_pair(hospital_id):
    """
    获取医院当前启用的密钥对。
    """
    return KeyPair.query.filter_by(hospital_id=hospital_id, is_active=True).order_by(KeyPair.id.desc()).first()


def _normalize_plaintext_value(value):
    """
    解密结果如果本质上是整数，则返回整数，便于前端展示。
    """
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError('Decrypted value is not finite')
        if value.is_integer():
            return int(value)
        return round(value, 6)
    return value


def _is_reasonable_plaintext(field, value):
    """
    判断解密结果是否落在合理范围内，用于老数据 key_id 缺失时的历史密钥兜底识别。
    """
    if value is None:
        return True

    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return False

    if not isinstance(value, (int, float)):
        return False

    min_value, max_value = FIELD_VALUE_HINTS.get(field, (-1000, 100000))
    return min_value <= value <= max_value


def _encrypt_payload(payload, public_key, partial=False):
    """
    将明文字段统一加密。
    partial=True 时只处理请求中显式传入的字段，适合编辑接口。
    """
    encrypted_values = {}

    for field in ENCRYPTED_FIELDS:
        if partial and field not in payload:
            continue

        raw_value = payload.get(field)
        if raw_value in (None, ''):
            encrypted_values[field] = None
            continue

        try:
            numeric_value = float(raw_value)
        except (TypeError, ValueError):
            raise ValueError(f'Invalid value for field {field}')

        encrypted_object = paillier_service.encrypt(numeric_value, public_key)
        encrypted_values[field] = paillier_service.serialize_encrypted_number(encrypted_object)

    return encrypted_values


def _decrypt_record_with_key_pair(record, key_pair):
    """
    使用指定密钥对解密整条记录。
    """
    public_key = paillier_service.deserialize_public_key(key_pair.public_key)
    private_key = paillier_service.deserialize_private_key(key_pair.private_key, public_key)

    decrypted_data = {}
    for field in ENCRYPTED_FIELDS:
        encrypted_value = getattr(record, field)
        if not encrypted_value:
            decrypted_data[field] = None
            continue

        encrypted_object = paillier_service.deserialize_encrypted_number(encrypted_value, public_key)
        decrypted_value = paillier_service.decrypt(encrypted_object, private_key)
        if not _is_reasonable_plaintext(field, decrypted_value):
            raise ValueError(f'Field {field} is not in a reasonable range')

        decrypted_data[field] = _normalize_plaintext_value(decrypted_value)

    return decrypted_data


def _get_candidate_key_pairs(record):
    """
    为老数据补 key_id 时，优先尝试“记录创建时间之前已存在”的历史密钥，
    再尝试剩余密钥，尽量减少误判。
    """
    all_key_pairs = KeyPair.query.filter_by(hospital_id=record.group_id).order_by(KeyPair.created_at.desc(), KeyPair.id.desc()).all()
    if not all_key_pairs:
        return []

    ordered_pairs = []
    seen_ids = set()

    if record.key_id:
        bound_key = next((item for item in all_key_pairs if item.id == record.key_id), None)
        if bound_key:
            ordered_pairs.append(bound_key)
            seen_ids.add(bound_key.id)

    if record.created_at:
        for key_pair in all_key_pairs:
            if key_pair.id in seen_ids:
                continue
            if key_pair.created_at and key_pair.created_at <= record.created_at:
                ordered_pairs.append(key_pair)
                seen_ids.add(key_pair.id)

    for key_pair in all_key_pairs:
        if key_pair.id in seen_ids:
            continue
        ordered_pairs.append(key_pair)
        seen_ids.add(key_pair.id)

    return ordered_pairs


def _resolve_record_key_pair(record):
    """
    优先使用记录绑定的 key_id；如果历史数据没有 key_id，则尝试自动识别并回填。
    """
    if record.key_id:
        bound_key = KeyPair.query.filter_by(id=record.key_id, hospital_id=record.group_id).first()
        if bound_key:
            return bound_key, False

    has_ciphertext = any(getattr(record, field) for field in ENCRYPTED_FIELDS)
    if not has_ciphertext:
        active_key = _get_active_key_pair(record.group_id)
        if active_key:
            record.key_id = active_key.id
            return active_key, True
        return None, False

    for key_pair in _get_candidate_key_pairs(record):
        try:
            _decrypt_record_with_key_pair(record, key_pair)
            repaired = record.key_id != key_pair.id
            record.key_id = key_pair.id
            return key_pair, repaired
        except Exception:
            continue

    return None, False


@data_bp.route('/', methods=['GET'])
@jwt_required()
def get_data_list():
    """
    获取数据列表。
    """
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404

    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)

    query = EncryptedData.query

    if current_user.role == 'admin':
        hospital_id = request.args.get('hospital_id')
        if hospital_id:
            query = query.filter_by(group_id=hospital_id)
    elif current_user.role == 'hospital':
        if not current_user.hospital_profile:
            return jsonify({'error': 'Hospital profile not found'}), 404
        query = query.filter_by(group_id=current_user.hospital_profile.id)
    elif current_user.role == 'doctor':
        if not current_user.doctor_profile:
            return jsonify({'error': 'Doctor profile not found'}), 404
        query = query.filter_by(doctor_id=current_user.doctor_profile.id)

    pagination = query.order_by(EncryptedData.id.desc()).paginate(page=page, per_page=per_page, error_out=False)

    data_list = []
    for item in pagination.items:
        item_dict = item.to_dict()
        hospital = Hospital.query.get(item.group_id)
        item_dict['hospital_name'] = hospital.name if hospital else 'Unknown'

        if item.doctor_id:
            doctor = Doctor.query.get(item.doctor_id)
            item_dict['doctor_name'] = doctor.name if doctor else 'Unknown'
        else:
            item_dict['doctor_name'] = 'System/History'

        data_list.append(item_dict)

    return jsonify({
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page,
        'data': data_list,
    }), 200


@data_bp.route('/', methods=['POST'])
@jwt_required()
def add_data():
    """
    新增数据时，使用医院当前启用密钥加密，并把 key_id 一并落库。
    """
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404

    data = request.get_json() or {}

    group_id = None
    doctor_id = None

    if current_user.role == 'doctor':
        if not current_user.doctor_profile:
            return jsonify({'error': 'Doctor profile not found'}), 404
        doctor_id = current_user.doctor_profile.id
        group_id = current_user.doctor_profile.hospital_id
    elif current_user.role == 'hospital':
        if not current_user.hospital_profile:
            return jsonify({'error': 'Hospital profile not found'}), 404
        group_id = current_user.hospital_profile.id
    elif current_user.role == 'admin':
        group_id = data.get('hospital_id')
        if not group_id:
            return jsonify({'error': 'Admin must specify hospital_id'}), 400

    if not group_id:
        return jsonify({'error': 'Cannot determine hospital affiliation'}), 400

    key_pair = _get_active_key_pair(group_id)
    if not key_pair:
        return jsonify({'error': 'No active encryption key for this hospital'}), 400

    public_key = paillier_service.deserialize_public_key(key_pair.public_key)

    try:
        encrypted_values = _encrypt_payload(data, public_key, partial=False)
        max_id = db.session.query(db.func.max(EncryptedData.id)).scalar()
        new_id = (max_id or 0) + 1

        new_record = EncryptedData(
            id=new_id,
            group_id=group_id,
            doctor_id=doctor_id,
            key_id=key_pair.id,
            **encrypted_values,
        )

        db.session.add(new_record)
        db.session.commit()

        return jsonify({
            'message': 'Data encrypted and saved successfully',
            'id': new_id,
            'key_id': key_pair.id,
        }), 201
    except ValueError as exc:
        db.session.rollback()
        return jsonify({'error': str(exc)}), 400
    except Exception as exc:
        db.session.rollback()
        return jsonify({'error': str(exc)}), 500


@data_bp.route('/<int:data_id>', methods=['PUT'])
@jwt_required()
def update_data(data_id):
    """
    修改数据时必须继续使用该记录绑定的密钥，避免一条记录内混入多把密钥。
    """
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404

    record = EncryptedData.query.get(data_id)
    if not record:
        return jsonify({'error': 'Data not found'}), 404

    permission_error = _check_record_permission(current_user, record)
    if permission_error:
        return permission_error

    data = request.get_json() or {}

    try:
        key_pair, repaired = _resolve_record_key_pair(record)
        if not key_pair:
            return jsonify({'error': 'No matching encryption key found for this record'}), 400

        public_key = paillier_service.deserialize_public_key(key_pair.public_key)
        encrypted_values = _encrypt_payload(data, public_key, partial=True)

        if not encrypted_values and repaired:
            db.session.commit()
            return jsonify({'message': 'Record key binding repaired successfully', 'key_id': record.key_id}), 200

        if not encrypted_values:
            return jsonify({'error': 'No valid fields provided for update'}), 400

        for field, encrypted_value in encrypted_values.items():
            setattr(record, field, encrypted_value)

        record.key_id = key_pair.id
        db.session.commit()
        return jsonify({'message': 'Data updated successfully', 'key_id': record.key_id}), 200
    except ValueError as exc:
        db.session.rollback()
        return jsonify({'error': str(exc)}), 400
    except Exception as exc:
        db.session.rollback()
        return jsonify({'error': str(exc)}), 500


@data_bp.route('/<int:data_id>', methods=['DELETE'])
@jwt_required()
def delete_data(data_id):
    """
    删除数据。
    """
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404

    record = EncryptedData.query.get(data_id)
    if not record:
        return jsonify({'error': 'Data not found'}), 404

    permission_error = _check_record_permission(current_user, record)
    if permission_error:
        return permission_error

    try:
        db.session.delete(record)
        db.session.commit()
        return jsonify({'message': 'Data deleted successfully'}), 200
    except Exception as exc:
        db.session.rollback()
        return jsonify({'error': str(exc)}), 500


@data_bp.route('/decrypt', methods=['POST'])
@jwt_required()
def decrypt_data():
    """
    解密数据详情。
    """
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404

    request_data = request.get_json() or {}
    data_id = request_data.get('data_id')
    if not data_id:
        return jsonify({'error': 'Missing data_id'}), 400

    record = EncryptedData.query.get(data_id)
    if not record:
        return jsonify({'error': 'Data not found'}), 404

    permission_error = _check_record_permission(current_user, record)
    if permission_error:
        return permission_error

    try:
        key_pair, repaired = _resolve_record_key_pair(record)
        if not key_pair:
            return jsonify({'error': 'No matching encryption key found for this record'}), 400

        decrypted_data = _decrypt_record_with_key_pair(record, key_pair)
        if repaired:
            db.session.commit()

        return jsonify({
            'id': record.id,
            'key_id': record.key_id,
            'decrypted_data': decrypted_data,
        }), 200
    except Exception as exc:
        db.session.rollback()
        return jsonify({'error': f'Decryption failed: {str(exc)}'}), 500
