from datetime import datetime
import threading
import uuid

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.api.data import ENCRYPTED_FIELDS, _resolve_record_key_pair
from backend.models import Doctor, EncryptedData, Hospital, User, db
from backend.service.Paillier import paillier_service

analysis_bp = Blueprint('analysis', __name__)

ANALYSIS_JOBS = {}
ANALYSIS_JOB_LOCK = threading.Lock()

FIELD_LABELS = {
    'cirrhosis': '肝硬化标记',
    'age': '年龄',
    'sex': '性别',
    'cholesterol': '胆固醇',
    'triglyceride': '甘油三酯',
    'HDL': 'HDL',
    'LDL': 'LDL',
    'PathDiagNum': '病例诊号',
    'BMI': 'BMI',
    'ALT': 'ALT',
    'AST': 'AST',
    'glucose': '血糖',
}

# 匹配规则说明：
# 1. 离散字段采用精确匹配，例如性别、病例诊号、二分类标签。
# 2. 连续数值采用容差匹配，同时支持绝对偏差和相对偏差。
#    实际比较时取二者中更宽松的范围，避免高值样本过严、低值样本过窄。
METRIC_MATCH_RULES = {
    'cirrhosis': {
        'mode': 'exact',
        'tolerance': 0,
        'relative_ratio': 0,
        'description': '二分类标记，要求精确匹配',
    },
    'sex': {
        'mode': 'exact',
        'tolerance': 0,
        'relative_ratio': 0,
        'description': '性别字段，要求精确匹配',
    },
    'PathDiagNum': {
        'mode': 'exact',
        'tolerance': 0,
        'relative_ratio': 0,
        'description': '病例诊号用于标识具体病例，要求精确匹配',
    },
    'age': {
        'mode': 'tolerance',
        'tolerance': 3,
        'relative_ratio': 0,
        'description': '年龄允许前后 3 岁波动',
    },
    'BMI': {
        'mode': 'tolerance',
        'tolerance': 2.0,
        'relative_ratio': 0.08,
        'description': 'BMI 允许 ±2.0 或 8% 的合理波动',
    },
    'glucose': {
        'mode': 'tolerance',
        'tolerance': 15,
        'relative_ratio': 0.10,
        'description': '血糖允许 ±15 或 10% 的合理波动',
    },
    'cholesterol': {
        'mode': 'tolerance',
        'tolerance': 20,
        'relative_ratio': 0.10,
        'description': '胆固醇允许 ±20 或 10% 的合理波动',
    },
    'triglyceride': {
        'mode': 'tolerance',
        'tolerance': 30,
        'relative_ratio': 0.15,
        'description': '甘油三酯允许 ±30 或 15% 的合理波动',
    },
    'HDL': {
        'mode': 'tolerance',
        'tolerance': 10,
        'relative_ratio': 0.12,
        'description': 'HDL 允许 ±10 或 12% 的合理波动',
    },
    'LDL': {
        'mode': 'tolerance',
        'tolerance': 15,
        'relative_ratio': 0.12,
        'description': 'LDL 允许 ±15 或 12% 的合理波动',
    },
    'ALT': {
        'mode': 'tolerance',
        'tolerance': 8,
        'relative_ratio': 0.15,
        'description': 'ALT 允许 ±8 或 15% 的合理波动',
    },
    'AST': {
        'mode': 'tolerance',
        'tolerance': 8,
        'relative_ratio': 0.15,
        'description': 'AST 允许 ±8 或 15% 的合理波动',
    },
}


def _job_timestamp():
    return datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')


def _serialize_job(job):
    return {
        'job_id': job['job_id'],
        'status': job['status'],
        'progress': job['progress'],
        'message': job['message'],
        'error': job.get('error'),
        'created_at': job.get('created_at'),
        'started_at': job.get('started_at'),
        'finished_at': job.get('finished_at'),
        'result': job.get('result'),
        'hospital_id': job.get('hospital_id'),
        'doctor_id': job.get('doctor_id'),
        'record_id': job.get('record_id'),
    }


def _render_backend_progress(job_id, progress, message):
    width = 24
    filled = int(progress / 100 * width)
    bar = '#' * filled + '-' * (width - filled)
    print(f'[analysis-job {job_id}] [{bar}] {progress:>3}% {message}')


def _create_job(hospital_id, doctor_id, record_id):
    job_id = uuid.uuid4().hex
    job = {
        'job_id': job_id,
        'status': 'pending',
        'progress': 0,
        'message': '等待启动分析任务',
        'error': None,
        'created_at': _job_timestamp(),
        'started_at': None,
        'finished_at': None,
        'result': None,
        'hospital_id': hospital_id,
        'doctor_id': doctor_id,
        'record_id': record_id,
    }
    with ANALYSIS_JOB_LOCK:
        ANALYSIS_JOBS[job_id] = job
    return job


def _update_job(job_id, **kwargs):
    with ANALYSIS_JOB_LOCK:
        job = ANALYSIS_JOBS.get(job_id)
        if not job:
            return None
        job.update(kwargs)
        snapshot = dict(job)

    if 'progress' in kwargs or 'message' in kwargs:
        _render_backend_progress(job_id, snapshot.get('progress', 0), snapshot.get('message', ''))
    return snapshot


def _get_job(job_id):
    with ANALYSIS_JOB_LOCK:
        job = ANALYSIS_JOBS.get(job_id)
        return dict(job) if job else None


def _get_current_user():
    return User.query.get(get_jwt_identity())


def _get_accessible_hospitals(current_user):
    if current_user.role == 'admin':
        return Hospital.query.order_by(Hospital.id.asc()).all()

    if current_user.role == 'doctor' and current_user.doctor_profile:
        hospital = Hospital.query.get(current_user.doctor_profile.hospital_id)
        return [hospital] if hospital else []

    return []


def _resolve_scope_hospital(current_user, hospital_id):
    accessible_hospitals = _get_accessible_hospitals(current_user)

    if current_user.role == 'doctor':
        if not current_user.doctor_profile:
            return None, accessible_hospitals, jsonify({'error': 'Doctor profile not found'}), 404

        target_hospital = Hospital.query.get(current_user.doctor_profile.hospital_id)
        if not target_hospital:
            return None, accessible_hospitals, jsonify({'error': 'Hospital profile not found'}), 404

        return target_hospital, accessible_hospitals, None, None

    if not hospital_id:
        return None, accessible_hospitals, None, None

    target_hospital = next((item for item in accessible_hospitals if item.id == hospital_id), None)
    if not target_hospital:
        return None, accessible_hospitals, jsonify({'error': 'Hospital not found or permission denied'}), 403

    return target_hospital, accessible_hospitals, None, None


def _get_accessible_doctors(current_user, scope_hospital):
    if current_user.role == 'doctor' and current_user.doctor_profile:
        return [current_user.doctor_profile]

    if current_user.role == 'admin' and scope_hospital:
        return Doctor.query.filter_by(hospital_id=scope_hospital.id).order_by(Doctor.id.asc()).all()

    return []


def _resolve_scope_doctor(current_user, scope_hospital, doctor_id):
    accessible_doctors = _get_accessible_doctors(current_user, scope_hospital)

    if current_user.role == 'doctor':
        if not current_user.doctor_profile:
            return None, accessible_doctors, jsonify({'error': 'Doctor profile not found'}), 404
        return current_user.doctor_profile, accessible_doctors, None, None

    if not doctor_id:
        return None, accessible_doctors, None, None

    target_doctor = next((item for item in accessible_doctors if item.id == doctor_id), None)
    if not target_doctor:
        return None, accessible_doctors, jsonify({'error': 'Doctor not found or permission denied'}), 403

    return target_doctor, accessible_doctors, None, None


def _serialize_hospital_options(hospital_list):
    return [{'hospital_id': item.id, 'name': item.name} for item in hospital_list if item]


def _serialize_doctor_options(doctor_list):
    return [
        {
            'doctor_id': item.id,
            'name': item.name or (item.user.username if item.user else f'医生{item.id}'),
        }
        for item in doctor_list
    ]


def _load_record_options(scope_hospital, scope_doctor):
    if not scope_hospital or not scope_doctor:
        return []

    record_list = EncryptedData.query.filter_by(
        group_id=scope_hospital.id,
        doctor_id=scope_doctor.id,
    ).order_by(EncryptedData.created_at.desc(), EncryptedData.id.desc()).all()

    return [
        {
            'record_id': item.id,
            'key_id': item.key_id,
            'created_at': item.created_at.strftime('%Y-%m-%d %H:%M:%S') if item.created_at else None,
        }
        for item in record_list
    ]


def _build_overview_payload(current_user, hospital_id=None, doctor_id=None):
    scope_hospital, accessible_hospitals, error_response, status_code = _resolve_scope_hospital(current_user, hospital_id)
    if error_response is not None:
        return None, error_response, status_code

    scope_doctor, accessible_doctors, error_response, status_code = _resolve_scope_doctor(current_user, scope_hospital, doctor_id)
    if error_response is not None:
        return None, error_response, status_code

    return {
        'hospital_options': _serialize_hospital_options(accessible_hospitals),
        'doctor_options': _serialize_doctor_options(accessible_doctors),
        'record_options': _load_record_options(scope_hospital, scope_doctor),
        'selected_hospital_id': scope_hospital.id if scope_hospital else None,
        'selected_doctor_id': scope_doctor.id if scope_doctor else None,
        'summary': {
            'scope_hospital_name': scope_hospital.name if scope_hospital else None,
            'scope_doctor_name': (
                scope_doctor.name or (scope_doctor.user.username if scope_doctor and scope_doctor.user else None)
            ) if scope_doctor else None,
            'has_result': False,
        },
        'target_record': None,
        'analysis_results': [],
    }, None, None


def _validate_target_record(current_user, hospital_id, doctor_id, record_id):
    scope_hospital, _accessible_hospitals, error_response, status_code = _resolve_scope_hospital(current_user, hospital_id)
    if error_response is not None:
        return None, None, None, error_response, status_code

    scope_doctor, _accessible_doctors, error_response, status_code = _resolve_scope_doctor(current_user, scope_hospital, doctor_id)
    if error_response is not None:
        return None, None, None, error_response, status_code

    if not scope_hospital or not scope_doctor or not record_id:
        return None, None, None, jsonify({'error': 'hospital_id、doctor_id、record_id 均不能为空'}), 400

    target_record = EncryptedData.query.filter_by(
        id=record_id,
        group_id=scope_hospital.id,
        doctor_id=scope_doctor.id,
    ).first()
    if not target_record:
        return None, None, None, jsonify({'error': 'Target record not found or permission denied'}), 404

    return scope_hospital, scope_doctor, target_record, None, None


def _build_same_key_records(scope_hospital, target_record):
    return EncryptedData.query.filter_by(
        group_id=scope_hospital.id,
        key_id=target_record.key_id,
    ).order_by(EncryptedData.id.asc()).all()


def _resolve_allowed_deviation(field, baseline_value):
    """
    根据指标规则计算允许偏差。
    容差规则取绝对偏差和相对偏差两者中的较大值，
    让同一套规则更适合不同量级的医疗指标。
    """
    rule = METRIC_MATCH_RULES.get(field, {'mode': 'exact', 'tolerance': 0, 'relative_ratio': 0})
    if rule['mode'] == 'exact':
        return 0.0

    absolute_tolerance = float(rule.get('tolerance', 0) or 0)
    relative_ratio = float(rule.get('relative_ratio', 0) or 0)
    relative_tolerance = abs(float(baseline_value)) * relative_ratio
    return max(absolute_tolerance, relative_tolerance)


def _is_metric_match(field, diff_value, baseline_value):
    rule = METRIC_MATCH_RULES.get(field, {'mode': 'exact', 'tolerance': 0, 'relative_ratio': 0})
    if rule['mode'] == 'exact':
        return diff_value == 0

    allowed_deviation = _resolve_allowed_deviation(field, baseline_value)
    return abs(diff_value) <= allowed_deviation


def _build_indicator_report(target_record, same_key_records, public_key, private_key, progress_callback=None):
    indicator_reports = []
    similarity_scores = []
    total_fields = len(ENCRYPTED_FIELDS)

    for index, field in enumerate(ENCRYPTED_FIELDS, start=1):
        target_ciphertext = getattr(target_record, field)
        if not target_ciphertext:
            if progress_callback:
                progress_callback(index, total_fields, FIELD_LABELS.get(field, field))
            continue

        target_encrypted = paillier_service.deserialize_encrypted_number(target_ciphertext, public_key)
        target_value = paillier_service.decrypt(target_encrypted, private_key)
        allowed_deviation = _resolve_allowed_deviation(field, target_value)

        compared_count = 0
        match_count = 0

        for candidate_record in same_key_records:
            candidate_ciphertext = getattr(candidate_record, field)
            if not candidate_ciphertext:
                continue

            compared_count += 1
            candidate_encrypted = paillier_service.deserialize_encrypted_number(candidate_ciphertext, public_key)
            encrypted_diff = target_encrypted - candidate_encrypted
            diff_value = paillier_service.decrypt(encrypted_diff, private_key)

            if _is_metric_match(field, float(diff_value), target_value):
                match_count += 1

        similarity_score = round(match_count / compared_count * 100, 2) if compared_count else 0.0
        match_rule = METRIC_MATCH_RULES.get(field, {'mode': 'exact', 'tolerance': 0, 'relative_ratio': 0, 'description': '默认精确匹配'})

        indicator_reports.append({
            'field': field,
            'label': FIELD_LABELS.get(field, field),
            'match_count': match_count,
            'compared_count': compared_count,
            'similarity_score': similarity_score,
            'match_mode': match_rule['mode'],
            'tolerance': round(allowed_deviation, 4) if match_rule['mode'] != 'exact' else 0,
            'base_tolerance': match_rule.get('tolerance', 0),
            'relative_ratio': match_rule.get('relative_ratio', 0),
            'tolerance_description': match_rule['description'],
        })
        similarity_scores.append(similarity_score)

        if progress_callback:
            progress_callback(index, total_fields, FIELD_LABELS.get(field, field))

    total_reference_index = round(sum(similarity_scores) / len(similarity_scores), 2) if similarity_scores else 0.0
    indicator_reports.sort(key=lambda item: item['similarity_score'], reverse=True)
    return indicator_reports, total_reference_index


def _build_report_payload(scope_hospital, scope_doctor, target_record, same_key_records, indicator_reports, total_reference_index):
    return {
        'summary': {
            'scope_hospital_name': scope_hospital.name,
            'scope_doctor_name': scope_doctor.name or (scope_doctor.user.username if scope_doctor.user else f'医生{scope_doctor.id}'),
            'target_record_id': target_record.id,
            'same_key_record_count': len(same_key_records),
            'indicator_count': len(indicator_reports),
            'total_reference_index': total_reference_index,
            'has_result': True,
        },
        'target_record': {
            'record_id': target_record.id,
            'key_id': target_record.key_id,
            'created_at': target_record.created_at.strftime('%Y-%m-%d %H:%M:%S') if target_record.created_at else None,
        },
        'analysis_results': indicator_reports,
    }


def _generate_report(scope_hospital, scope_doctor, target_record, progress_callback=None):
    key_pair, _ = _resolve_record_key_pair(target_record)
    if not key_pair:
        raise ValueError('Target record key not found')

    if progress_callback:
        progress_callback(5, '正在准备密钥和目标记录')

    public_key = paillier_service.deserialize_public_key(key_pair.public_key)
    private_key = paillier_service.deserialize_private_key(key_pair.private_key, public_key)

    if progress_callback:
        progress_callback(12, '正在加载同密钥样本数据')

    same_key_records = _build_same_key_records(scope_hospital, target_record)

    def on_indicator_progress(current, total, label):
        progress = 15 + int(current / max(total, 1) * 80)
        if progress_callback:
            progress_callback(min(progress, 95), f'正在分析指标：{label}')

    indicator_reports, total_reference_index = _build_indicator_report(
        target_record,
        same_key_records,
        public_key,
        private_key,
        progress_callback=on_indicator_progress,
    )

    if progress_callback:
        progress_callback(98, '正在整理分析报告')

    return _build_report_payload(
        scope_hospital,
        scope_doctor,
        target_record,
        same_key_records,
        indicator_reports,
        total_reference_index,
    )


@analysis_bp.route('/overview', methods=['GET'])
@jwt_required()
def get_analysis_overview():
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404
    if current_user.role not in ['admin', 'doctor']:
        return jsonify({'error': 'Permission denied'}), 403

    hospital_id = request.args.get('hospital_id', type=int)
    doctor_id = request.args.get('doctor_id', type=int)

    payload, error_response, status_code = _build_overview_payload(current_user, hospital_id, doctor_id)
    if error_response is not None:
        return error_response, status_code

    return jsonify(payload), 200


@analysis_bp.route('/run', methods=['POST'])
@jwt_required()
def run_analysis():
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404
    if current_user.role not in ['admin', 'doctor']:
        return jsonify({'error': 'Permission denied'}), 403

    payload = request.get_json() or {}
    hospital_id = payload.get('hospital_id')
    doctor_id = payload.get('doctor_id')
    record_id = payload.get('record_id')

    scope_hospital, scope_doctor, target_record, error_response, status_code = _validate_target_record(
        current_user,
        hospital_id,
        doctor_id,
        record_id,
    )
    if error_response is not None:
        return error_response, status_code

    try:
        return jsonify(_generate_report(scope_hospital, scope_doctor, target_record)), 200
    except Exception as exc:
        return jsonify({'error': str(exc)}), 500


def _run_analysis_job(app, job_id, hospital_id, doctor_id, record_id):
    with app.app_context():
        try:
            scope_hospital = Hospital.query.get(hospital_id)
            scope_doctor = Doctor.query.get(doctor_id)
            target_record = EncryptedData.query.get(record_id)
            if not scope_hospital or not scope_doctor or not target_record:
                raise ValueError('分析任务的医院、医生或目标记录不存在')

            _update_job(job_id, status='running', started_at=_job_timestamp(), progress=1, message='分析任务已启动')

            def on_progress(progress, message):
                _update_job(job_id, progress=progress, message=message)

            result = _generate_report(scope_hospital, scope_doctor, target_record, progress_callback=on_progress)
            _update_job(
                job_id,
                status='completed',
                progress=100,
                message='分析报告已生成',
                finished_at=_job_timestamp(),
                result=result,
            )
        except Exception as exc:
            db.session.rollback()
            _update_job(
                job_id,
                status='failed',
                progress=100,
                message='分析任务执行失败',
                error=str(exc),
                finished_at=_job_timestamp(),
            )
        finally:
            db.session.remove()


@analysis_bp.route('/run/async', methods=['POST'])
@jwt_required()
def run_analysis_async():
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404
    if current_user.role not in ['admin', 'doctor']:
        return jsonify({'error': 'Permission denied'}), 403

    payload = request.get_json() or {}
    hospital_id = payload.get('hospital_id')
    doctor_id = payload.get('doctor_id')
    record_id = payload.get('record_id')

    scope_hospital, scope_doctor, target_record, error_response, status_code = _validate_target_record(
        current_user,
        hospital_id,
        doctor_id,
        record_id,
    )
    if error_response is not None:
        return error_response, status_code

    job = _create_job(scope_hospital.id, scope_doctor.id, target_record.id)
    app = current_app._get_current_object()
    thread = threading.Thread(
        target=_run_analysis_job,
        args=(app, job['job_id'], scope_hospital.id, scope_doctor.id, target_record.id),
        daemon=True,
    )
    thread.start()

    return jsonify({
        'message': '分析任务已进入后台异步队列',
        'job': _serialize_job(job),
    }), 202


@analysis_bp.route('/jobs/<job_id>', methods=['GET'])
@jwt_required()
def get_analysis_job(job_id):
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404
    if current_user.role not in ['admin', 'doctor']:
        return jsonify({'error': 'Permission denied'}), 403

    job = _get_job(job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404

    accessible_hospital_ids = {item.id for item in _get_accessible_hospitals(current_user)}
    scope_hospital = Hospital.query.get(job['hospital_id']) if job.get('hospital_id') else None
    accessible_doctor_ids = {item.id for item in _get_accessible_doctors(current_user, scope_hospital)}

    if job.get('hospital_id') not in accessible_hospital_ids:
        return jsonify({'error': 'Permission denied'}), 403
    if current_user.role == 'doctor' and job.get('doctor_id') not in accessible_doctor_ids:
        return jsonify({'error': 'Permission denied'}), 403

    return jsonify(_serialize_job(job)), 200
