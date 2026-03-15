from datetime import datetime
import json
import threading
import uuid

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.api.data import _decrypt_record_with_key_pair, _resolve_record_key_pair
from backend.models import (
    AgeMetricTrendStat,
    Doctor,
    EncryptedData,
    Hospital,
    HospitalComparisonStat,
    MetricAverageStat,
    User,
    db,
)
from backend.service.Paillier import paillier_service

statistics_bp = Blueprint('statistics', __name__)

AVERAGE_FIELDS = [
    ('BMI', '\u0042\u004d\u0049'),
    ('glucose', '\u8840\u7cd6'),
    ('cholesterol', '\u80c6\u56fa\u9187'),
    ('triglyceride', '\u7518\u6cb9\u4e09\u916f'),
    ('HDL', '\u9ad8\u5bc6\u5ea6\u8102\u86cb\u767d'),
    ('LDL', '\u4f4e\u5bc6\u5ea6\u8102\u86cb\u767d'),
    ('ALT', 'ALT'),
    ('AST', 'AST'),
]
FIELD_LABEL_MAP = {field: label for field, label in AVERAGE_FIELDS}
AVERAGE_FIELD_ORDER = {field: index for index, (field, _) in enumerate(AVERAGE_FIELDS)}

AGE_BUCKETS = [
    (0, 20, '0-20'),
    (21, 30, '21-30'),
    (31, 40, '31-40'),
    (41, 50, '41-50'),
    (51, 60, '51-60'),
    (61, 70, '61-70'),
    (71, 200, '71+'),
]
AGE_BUCKET_ORDER = {label: index for index, (_, _, label) in enumerate(AGE_BUCKETS)}
DEFAULT_TREND_FIELD = 'BMI'

STATISTICS_JOBS = {}
STATISTICS_JOB_LOCK = threading.Lock()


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
        'results': job.get('results', []),
        'hospital_ids': job.get('hospital_ids', []),
    }


def _render_backend_progress(job_id, progress, message):
    width = 24
    filled = int(progress / 100 * width)
    bar = '#' * filled + '-' * (width - filled)
    print(f'[statistics-job {job_id}] [{bar}] {progress:>3}% {message}')


def _create_job(hospital_ids):
    job_id = uuid.uuid4().hex
    job = {
        'job_id': job_id,
        'status': 'pending',
        'progress': 0,
        'message': '\u7b49\u5f85\u542f\u52a8\u7edf\u8ba1\u4efb\u52a1',
        'error': None,
        'created_at': _job_timestamp(),
        'started_at': None,
        'finished_at': None,
        'results': [],
        'hospital_ids': hospital_ids,
    }
    with STATISTICS_JOB_LOCK:
        STATISTICS_JOBS[job_id] = job
    return job


def _update_job(job_id, **kwargs):
    with STATISTICS_JOB_LOCK:
        job = STATISTICS_JOBS.get(job_id)
        if not job:
            return None
        job.update(kwargs)
        snapshot = dict(job)
    if 'progress' in kwargs or 'message' in kwargs:
        _render_backend_progress(job_id, snapshot.get('progress', 0), snapshot.get('message', ''))
    return snapshot


def _get_job(job_id):
    with STATISTICS_JOB_LOCK:
        job = STATISTICS_JOBS.get(job_id)
        return dict(job) if job else None


def _get_current_user():
    return User.query.get(get_jwt_identity())


def _get_accessible_hospitals(current_user):
    if current_user.role == 'admin':
        return Hospital.query.order_by(Hospital.id.asc()).all()
    if current_user.role == 'hospital' and current_user.hospital_profile:
        return [current_user.hospital_profile]
    return []


def _resolve_scope_hospital(current_user):
    accessible_hospitals = _get_accessible_hospitals(current_user)
    requested_hospital_id = request.args.get('hospital_id', type=int)

    if current_user.role == 'hospital':
        if not current_user.hospital_profile:
            return None, accessible_hospitals, jsonify({'error': 'Hospital profile not found'}), 404
        return current_user.hospital_profile, accessible_hospitals, None, None

    if requested_hospital_id is None:
        return None, accessible_hospitals, None, None

    target_hospital = next((item for item in accessible_hospitals if item.id == requested_hospital_id), None)
    if not target_hospital:
        return None, accessible_hospitals, jsonify({'error': 'Hospital not found or permission denied'}), 403

    return target_hospital, accessible_hospitals, None, None


def _resolve_recalculate_targets(current_user, payload):
    accessible_hospitals = _get_accessible_hospitals(current_user)

    if current_user.role == 'hospital':
        if not current_user.hospital_profile:
            return None, jsonify({'error': 'Hospital profile not found'}), 404
        return [current_user.hospital_profile], None, None

    requested_hospital_id = (payload or {}).get('hospital_id')
    if not requested_hospital_id:
        return None, jsonify({'error': 'Please select a hospital before recalculating statistics'}), 400

    target_hospital = next((item for item in accessible_hospitals if item.id == requested_hospital_id), None)
    if not target_hospital:
        return None, jsonify({'error': 'Hospital not found or permission denied'}), 403

    return [target_hospital], None, None


def _load_hospital_records(hospital_id):
    return EncryptedData.query.filter_by(group_id=hospital_id).order_by(EncryptedData.id.asc()).all()


def _decrypt_records(records, progress_callback=None):
    decrypted_records = []
    repaired = False
    total = len(records)

    for index, record in enumerate(records, start=1):
        key_pair, was_repaired = _resolve_record_key_pair(record)
        if key_pair:
            try:
                decrypted_values = _decrypt_record_with_key_pair(record, key_pair)
                decrypted_records.append({
                    'record': record,
                    'key_pair': key_pair,
                    'values': decrypted_values,
                })
                if was_repaired:
                    repaired = True
            except Exception:
                pass

        if progress_callback and (index == total or index % 20 == 0):
            progress_callback(index, total)

    if repaired:
        db.session.commit()

    return decrypted_records


def _calculate_homomorphic_summary(records, field):
    key_groups = {}

    for item in records:
        encrypted_text = getattr(item['record'], field)
        key_pair = item['key_pair']
        if not encrypted_text or not key_pair:
            continue

        key_groups.setdefault(key_pair.id, {'key_pair': key_pair, 'encrypted_numbers': []})
        public_key = paillier_service.deserialize_public_key(key_pair.public_key)
        encrypted_number = paillier_service.deserialize_encrypted_number(encrypted_text, public_key)
        key_groups[key_pair.id]['encrypted_numbers'].append(encrypted_number)

    total_sum = 0.0
    total_count = 0
    encrypted_sum_payload = []
    for group in key_groups.values():
        encrypted_numbers = group['encrypted_numbers']
        if not encrypted_numbers:
            continue
        public_key = paillier_service.deserialize_public_key(group['key_pair'].public_key)
        private_key = paillier_service.deserialize_private_key(group['key_pair'].private_key, public_key)
        encrypted_sum = paillier_service.get_sum(encrypted_numbers)
        decrypted_sum = paillier_service.decrypt(encrypted_sum, private_key)
        encrypted_sum_payload.append({
            'key_id': group['key_pair'].id,
            'sample_count': len(encrypted_numbers),
            'ciphertext': paillier_service.serialize_encrypted_number(encrypted_sum),
        })
        total_sum += float(decrypted_sum)
        total_count += len(encrypted_numbers)

    if total_count == 0:
        return {
            'sample_count': 0,
            'total_sum': None,
            'average': None,
            'encrypted_sum_payload': None,
        }

    return {
        'sample_count': total_count,
        'total_sum': round(total_sum, 4),
        'average': round(total_sum / total_count, 4),
        'encrypted_sum_payload': json.dumps(encrypted_sum_payload, ensure_ascii=False),
    }


def _build_metric_averages(records):
    results = []
    for field, label in AVERAGE_FIELDS:
        plaintext_values = [float(item['values'][field]) for item in records if isinstance(item['values'].get(field), (int, float))]
        if not plaintext_values:
            continue

        plaintext_average = round(sum(plaintext_values) / len(plaintext_values), 4)
        homomorphic_summary = _calculate_homomorphic_summary(records, field)
        homomorphic_average = homomorphic_summary['average']
        results.append({
            'field': field,
            'label': label,
            'count': len(plaintext_values),
            'plaintext_average': plaintext_average,
            'homomorphic_average': homomorphic_average,
            'difference': None if homomorphic_average is None else round(abs(homomorphic_average - plaintext_average), 6),
            'encrypted_sum_payload': homomorphic_summary['encrypted_sum_payload'],
        })
    return results


def _build_age_metric_trends(records):
    trend_map = {}
    for field, label in AVERAGE_FIELDS:
        trend_map[field] = {
            'field': field,
            'label': label,
            'buckets': {
                bucket_label: {
                    'label': bucket_label,
                    'count': 0,
                    'metric_average': None,
                    'encrypted_sum_payload': None,
                    '_values': [],
                    '_records': [],
                }
                for _, _, bucket_label in AGE_BUCKETS
            }
        }

    for item in records:
        age = item['values'].get('age')
        if not isinstance(age, (int, float)):
            continue

        bucket_label = None
        for min_age, max_age, current_label in AGE_BUCKETS:
            if min_age <= age <= max_age:
                bucket_label = current_label
                break

        if not bucket_label:
            continue

        for field, _label in AVERAGE_FIELDS:
            bucket = trend_map[field]['buckets'][bucket_label]
            metric_value = item['values'].get(field)
            if isinstance(metric_value, (int, float)):
                bucket['_values'].append(float(metric_value))
                bucket['_records'].append(item)
            bucket['count'] += 1

    results = []
    for field, label in AVERAGE_FIELDS:
        bucket_list = []
        for _, _, bucket_label in AGE_BUCKETS:
            bucket = trend_map[field]['buckets'][bucket_label]
            values = bucket.pop('_values')
            bucket_records = bucket.pop('_records')
            if values:
                bucket['metric_average'] = round(sum(values) / len(values), 4)
                bucket['encrypted_sum_payload'] = _calculate_homomorphic_summary(bucket_records, field)['encrypted_sum_payload']
            bucket_list.append(bucket)
        results.append({'field': field, 'label': label, 'buckets': bucket_list})

    return results


def _upsert_hospital_comparison(hospital, records, calculated_at):
    age_values = [float(item['values']['age']) for item in records if isinstance(item['values'].get('age'), (int, float))]
    bmi_values = [float(item['values']['BMI']) for item in records if isinstance(item['values'].get('BMI'), (int, float))]
    age_homomorphic_summary = _calculate_homomorphic_summary(records, 'age')
    bmi_homomorphic_summary = _calculate_homomorphic_summary(records, 'BMI')

    stat = HospitalComparisonStat.query.filter_by(hospital_id=hospital.id).first()
    if not stat:
        stat = HospitalComparisonStat(hospital_id=hospital.id)
        db.session.add(stat)

    stat.record_count = len(records)
    stat.doctor_count = Doctor.query.filter_by(hospital_id=hospital.id).count()
    stat.avg_age = round(sum(age_values) / len(age_values), 4) if age_values else None
    stat.avg_bmi = round(sum(bmi_values) / len(bmi_values), 4) if bmi_values else None
    stat.age_encrypted_sum_payload = age_homomorphic_summary['encrypted_sum_payload']
    stat.bmi_encrypted_sum_payload = bmi_homomorphic_summary['encrypted_sum_payload']
    stat.calculated_at = calculated_at


def _replace_metric_average_results(hospital_id, metric_averages, calculated_at):
    MetricAverageStat.query.filter_by(hospital_id=hospital_id).delete()
    for item in metric_averages:
        db.session.add(MetricAverageStat(
            hospital_id=hospital_id,
            field_name=item['field'],
            field_label=item['label'],
            sample_count=item['count'],
            plaintext_average=item['plaintext_average'],
            homomorphic_average=item['homomorphic_average'],
            difference=item['difference'],
            encrypted_sum_payload=item['encrypted_sum_payload'],
            calculated_at=calculated_at,
        ))


def _replace_age_metric_trend_results(hospital_id, age_metric_trends, calculated_at):
    AgeMetricTrendStat.query.filter_by(hospital_id=hospital_id).delete()
    for trend in age_metric_trends:
        for bucket in trend['buckets']:
            db.session.add(AgeMetricTrendStat(
                hospital_id=hospital_id,
                field_name=trend['field'],
                field_label=trend['label'],
                bucket_label=bucket['label'],
                sort_order=AGE_BUCKET_ORDER.get(bucket['label'], 999),
                record_count=bucket['count'],
                metric_average=bucket['metric_average'],
                encrypted_sum_payload=bucket['encrypted_sum_payload'],
                calculated_at=calculated_at,
            ))


def _store_hospital_statistics(hospital, decrypted_records, calculated_at):
    metric_averages = _build_metric_averages(decrypted_records)
    age_metric_trends = _build_age_metric_trends(decrypted_records)

    _upsert_hospital_comparison(hospital, decrypted_records, calculated_at)
    _replace_metric_average_results(hospital.id, metric_averages, calculated_at)
    _replace_age_metric_trend_results(hospital.id, age_metric_trends, calculated_at)

    return {
        'hospital_id': hospital.id,
        'hospital_name': hospital.name,
        'record_count': len(decrypted_records),
        'metric_count': len(metric_averages),
        'trend_metric_count': len(age_metric_trends),
        'calculated_at': calculated_at.strftime('%Y-%m-%d %H:%M:%S'),
    }


def _build_summary_from_result_tables(scope_hospital, accessible_hospitals):
    if scope_hospital:
        comparison = HospitalComparisonStat.query.filter_by(hospital_id=scope_hospital.id).first()
        metric_results = MetricAverageStat.query.filter_by(hospital_id=scope_hospital.id).all()
        trend_results = AgeMetricTrendStat.query.filter_by(hospital_id=scope_hospital.id).all()
        latest_times = [item.calculated_at for item in ([comparison] if comparison else []) + metric_results + trend_results if item and item.calculated_at]
        return {
            'hospital_count': 1,
            'doctor_count': comparison.doctor_count if comparison else Doctor.query.filter_by(hospital_id=scope_hospital.id).count(),
            'record_count': comparison.record_count if comparison else 0,
            'scope_hospital_id': scope_hospital.id,
            'scope_hospital_name': scope_hospital.name,
            'last_calculated_at': max(latest_times).strftime('%Y-%m-%d %H:%M:%S') if latest_times else None,
            'has_result': bool(comparison or metric_results or trend_results),
        }

    hospital_ids = [hospital.id for hospital in accessible_hospitals]
    comparison_list = HospitalComparisonStat.query.filter(HospitalComparisonStat.hospital_id.in_(hospital_ids)).all() if hospital_ids else []
    latest_times = [item.calculated_at for item in comparison_list if item.calculated_at]
    return {
        'hospital_count': len(accessible_hospitals),
        'doctor_count': sum(item.doctor_count or 0 for item in comparison_list),
        'record_count': sum(item.record_count or 0 for item in comparison_list),
        'scope_hospital_id': None,
        'scope_hospital_name': '\u5168\u90e8\u533b\u9662',
        'last_calculated_at': max(latest_times).strftime('%Y-%m-%d %H:%M:%S') if latest_times else None,
        'has_result': bool(comparison_list),
    }


def _load_comparison_results(accessible_hospitals):
    hospital_ids = [hospital.id for hospital in accessible_hospitals]
    result_list = HospitalComparisonStat.query.filter(HospitalComparisonStat.hospital_id.in_(hospital_ids)).all() if hospital_ids else []
    result_list.sort(key=lambda item: item.hospital_id)
    return [item.to_dict() for item in result_list]


def _load_metric_average_results(hospital_id):
    result_list = MetricAverageStat.query.filter_by(hospital_id=hospital_id).all()
    result_list.sort(key=lambda item: AVERAGE_FIELD_ORDER.get(item.field_name, 999))
    payload = []
    repaired = False
    for item in result_list:
        expected_label = FIELD_LABEL_MAP.get(item.field_name, item.field_label)
        if item.field_label != expected_label:
            item.field_label = expected_label
            repaired = True
        payload.append(item.to_dict())
    if repaired:
        db.session.commit()
    return payload


def _load_age_metric_trend_results(hospital_id, trend_field):
    result_list = AgeMetricTrendStat.query.filter_by(hospital_id=hospital_id, field_name=trend_field).order_by(AgeMetricTrendStat.sort_order.asc()).all()
    payload = []
    repaired = False
    for item in result_list:
        expected_label = FIELD_LABEL_MAP.get(item.field_name, item.field_label)
        if item.field_label != expected_label:
            item.field_label = expected_label
            repaired = True
        payload.append(item.to_dict())
    if repaired:
        db.session.commit()
    return payload


def _resolve_trend_field(requested_field):
    if requested_field in FIELD_LABEL_MAP:
        return requested_field
    return DEFAULT_TREND_FIELD


def _run_recalculate_job(app, job_id, hospital_ids):
    with app.app_context():
        try:
            hospitals = Hospital.query.filter(Hospital.id.in_(hospital_ids)).order_by(Hospital.id.asc()).all() if hospital_ids else []
            total_records = sum(EncryptedData.query.filter_by(group_id=hospital.id).count() for hospital in hospitals)
            processed_records = 0

            _update_job(job_id, status='running', started_at=_job_timestamp(), progress=1, message='\u7edf\u8ba1\u4efb\u52a1\u5df2\u542f\u52a8')

            results = []
            for index, hospital in enumerate(hospitals, start=1):
                _update_job(
                    job_id,
                    progress=max(_get_job(job_id)['progress'], 3),
                    message=f"\u6b63\u5728\u51c6\u5907\u533b\u9662 {hospital.name} ({index}/{len(hospitals)})",
                )

                encrypted_records = _load_hospital_records(hospital.id)
                local_processed = {'count': 0}

                def on_decrypt_progress(current, total):
                    nonlocal processed_records
                    delta = current - local_processed['count']
                    if delta < 0:
                        delta = 0
                    local_processed['count'] = current
                    processed_records += delta
                    if total_records > 0:
                        progress = 5 + int(processed_records / total_records * 70)
                    else:
                        progress = 75
                    _update_job(job_id, progress=min(progress, 78), message=f"\u6b63\u5728\u89e3\u5bc6 {hospital.name} \u7684\u539f\u59cb\u6570\u636e")

                decrypted_records = _decrypt_records(encrypted_records, progress_callback=on_decrypt_progress)
                _update_job(job_id, progress=min(82 + int(index / max(len(hospitals), 1) * 10), 92), message=f"\u6b63\u5728\u8ba1\u7b97 {hospital.name} \u7684\u7edf\u8ba1\u7ed3\u679c")

                calculated_at = datetime.utcnow()
                results.append(_store_hospital_statistics(hospital, decrypted_records, calculated_at))
                db.session.commit()

                final_progress = 92 if index < len(hospitals) else 98
                _update_job(job_id, progress=final_progress, message=f"{hospital.name} \u7edf\u8ba1\u5b8c\u6210")

            _update_job(job_id, status='completed', progress=100, message='\u7edf\u8ba1\u4efb\u52a1\u5df2\u5b8c\u6210', finished_at=_job_timestamp(), results=results)
        except Exception as exc:
            db.session.rollback()
            _update_job(job_id, status='failed', progress=100, message='\u7edf\u8ba1\u4efb\u52a1\u6267\u884c\u5931\u8d25', error=str(exc), finished_at=_job_timestamp())
        finally:
            db.session.remove()


@statistics_bp.route('/overview', methods=['GET'])
@jwt_required()
def get_statistics_overview():
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404
    if current_user.role not in ['admin', 'hospital']:
        return jsonify({'error': 'Permission denied'}), 403

    scope_hospital, accessible_hospitals, error_response, status_code = _resolve_scope_hospital(current_user)
    if error_response is not None:
        return error_response, status_code

    trend_field = _resolve_trend_field(request.args.get('trend_field'))

    response_payload = {
        'summary': _build_summary_from_result_tables(scope_hospital, accessible_hospitals),
        'hospital_options': [{'hospital_id': hospital.id, 'name': hospital.name} for hospital in accessible_hospitals],
        'trend_metric_options': [{'field': field, 'label': label} for field, label in AVERAGE_FIELDS],
        'selected_trend_field': trend_field,
        'selected_trend_label': FIELD_LABEL_MAP.get(trend_field),
        'comparison': [],
        'metric_averages': [],
        'age_trend': [],
    }

    if scope_hospital is None:
        response_payload['comparison'] = _load_comparison_results(accessible_hospitals)
    else:
        response_payload['metric_averages'] = _load_metric_average_results(scope_hospital.id)
        response_payload['age_trend'] = _load_age_metric_trend_results(scope_hospital.id, trend_field)

    return jsonify(response_payload), 200


@statistics_bp.route('/recalculate', methods=['POST'])
@jwt_required()
def recalculate_statistics():
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404
    if current_user.role not in ['admin', 'hospital']:
        return jsonify({'error': 'Permission denied'}), 403

    payload = request.get_json() or {}
    target_hospitals, error_response, status_code = _resolve_recalculate_targets(current_user, payload)
    if error_response is not None:
        return error_response, status_code

    result_list = []
    try:
        for hospital in target_hospitals:
            calculated_at = datetime.utcnow()
            decrypted_records = _decrypt_records(_load_hospital_records(hospital.id))
            result_list.append(_store_hospital_statistics(hospital, decrypted_records, calculated_at))
        db.session.commit()
        return jsonify({'message': 'Statistics recalculated successfully', 'results': result_list}), 200
    except Exception as exc:
        db.session.rollback()
        return jsonify({'error': str(exc)}), 500


@statistics_bp.route('/recalculate/async', methods=['POST'])
@jwt_required()
def recalculate_statistics_async():
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404
    if current_user.role not in ['admin', 'hospital']:
        return jsonify({'error': 'Permission denied'}), 403

    payload = request.get_json() or {}
    target_hospitals, error_response, status_code = _resolve_recalculate_targets(current_user, payload)
    if error_response is not None:
        return error_response, status_code

    hospital_ids = [hospital.id for hospital in target_hospitals]
    job = _create_job(hospital_ids)
    app = current_app._get_current_object()
    thread = threading.Thread(target=_run_recalculate_job, args=(app, job['job_id'], hospital_ids), daemon=True)
    thread.start()

    return jsonify({
        'message': '\u7edf\u8ba1\u4efb\u52a1\u5df2\u8fdb\u5165\u540e\u53f0\u5f02\u6b65\u961f\u5217',
        'job': _serialize_job(job),
    }), 202


@statistics_bp.route('/jobs/<job_id>', methods=['GET'])
@jwt_required()
def get_statistics_job(job_id):
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404
    if current_user.role not in ['admin', 'hospital']:
        return jsonify({'error': 'Permission denied'}), 403

    job = _get_job(job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404

    accessible_hospital_ids = {hospital.id for hospital in _get_accessible_hospitals(current_user)}
    if any(hospital_id not in accessible_hospital_ids for hospital_id in job.get('hospital_ids', [])):
        return jsonify({'error': 'Permission denied'}), 403

    return jsonify(_serialize_job(job)), 200
