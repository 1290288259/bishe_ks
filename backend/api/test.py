from datetime import datetime
import random

from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.models import User
from backend.service.Paillier import paillier_service

test_bp = Blueprint('test', __name__)


def _get_current_user():
    """
    获取当前登录用户。
    系统测试页面仅允许管理员访问，避免普通角色误触发测试任务。
    """
    current_user_id = get_jwt_identity()
    return User.query.get(current_user_id)


def _serialize_cipher(encrypted_number):
    """
    将密文对象序列化为可直接展示的结构。
    页面既可以展示完整密文，也可以展示前缀摘要，证明测试确实发生过。
    """
    payload = paillier_service.serialize_encrypted_number(encrypted_number)
    preview = payload if len(payload) <= 72 else f'{payload[:72]}...'
    return {
        'payload': payload,
        'preview': preview,
    }


def _normalize_number(value):
    """
    将解密结果整理为更适合展示的格式。
    对浮点数保留适度精度，整数则直接返回整数。
    """
    numeric_value = float(value)
    if numeric_value.is_integer():
        return int(numeric_value)
    return round(numeric_value, 6)


def _build_encrypt_decrypt_case(public_key, private_key):
    """
    测试一：加解密正确性。
    分别对整数和小数进行加密，再用私钥解密，验证结果与原文一致。
    """
    plaintext_values = [25, 36.5, 128]
    encrypted_items = []

    for index, value in enumerate(plaintext_values, start=1):
        encrypted_number = paillier_service.encrypt(value, public_key)
        decrypted_value = paillier_service.decrypt(encrypted_number, private_key)
        encrypted_items.append({
            'index': index,
            'plaintext': value,
            'ciphertext': _serialize_cipher(encrypted_number),
            'decrypted': _normalize_number(decrypted_value),
            'passed': abs(float(decrypted_value) - float(value)) < 1e-6,
        })

    return {
        'key': 'encrypt_decrypt',
        'name': '加解密测试',
        'description': '验证 Paillier 加密后可正确还原原始明文。',
        'expected': '所有样本解密结果应与原文完全一致。',
        'case_data': {
            'plaintext_values': plaintext_values,
            'encrypted_samples': encrypted_items,
        },
        'result': {
            'passed': all(item['passed'] for item in encrypted_items),
            'success_count': sum(1 for item in encrypted_items if item['passed']),
            'total_count': len(encrypted_items),
        }
    }


def _build_sum_case(public_key, private_key):
    """
    测试二：密文求和。
    对多条数值先逐条加密，再在密文状态下直接求和，最后解密验证结果。
    """
    plaintext_values = [125.5, 132.0, 118.5, 140.0]
    encrypted_numbers = [paillier_service.encrypt(value, public_key) for value in plaintext_values]
    encrypted_sum = paillier_service.get_sum(encrypted_numbers)
    decrypted_sum = paillier_service.decrypt(encrypted_sum, private_key)
    expected_sum = sum(plaintext_values)

    return {
        'key': 'homomorphic_sum',
        'name': '密文求和测试',
        'description': '验证不解密原始数据即可完成同态求和。',
        'expected': f'期望求和值为 {expected_sum}。',
        'case_data': {
            'plaintext_values': plaintext_values,
            'input_ciphertexts': [_serialize_cipher(item) for item in encrypted_numbers],
            'sum_ciphertext': _serialize_cipher(encrypted_sum),
        },
        'result': {
            'expected_plaintext_sum': expected_sum,
            'decrypted_sum': _normalize_number(decrypted_sum),
            'difference': round(abs(float(decrypted_sum) - float(expected_sum)), 10),
            'passed': abs(float(decrypted_sum) - float(expected_sum)) < 1e-6,
        }
    }


def _build_average_case(public_key, private_key):
    """
    测试三：密文求平均值。
    先在密文状态下求和，再除以样本数量，验证同态均值与明文均值一致。
    """
    plaintext_values = [23, 27, 31, 35, 29]
    encrypted_numbers = [paillier_service.encrypt(value, public_key) for value in plaintext_values]
    encrypted_average = paillier_service.get_average(encrypted_numbers)
    decrypted_average = paillier_service.decrypt(encrypted_average, private_key)
    expected_average = sum(plaintext_values) / len(plaintext_values)

    return {
        'key': 'homomorphic_average',
        'name': '密文求平均测试',
        'description': '验证密文求平均结果与明文直接求平均保持一致。',
        'expected': f'期望平均值为 {expected_average}。',
        'case_data': {
            'plaintext_values': plaintext_values,
            'sample_count': len(plaintext_values),
            'input_ciphertexts': [_serialize_cipher(item) for item in encrypted_numbers],
            'average_ciphertext': _serialize_cipher(encrypted_average),
        },
        'result': {
            'expected_plaintext_average': expected_average,
            'decrypted_average': _normalize_number(decrypted_average),
            'difference': round(abs(float(decrypted_average) - float(expected_average)), 10),
            'passed': abs(float(decrypted_average) - float(expected_average)) < 1e-6,
        }
    }


def _build_privacy_intersection_case(public_key, private_key):
    """
    测试四：隐私求交。
    使用“目标值 - 数据集元素”的密文差值，再乘随机扰动因子。
    若某项与目标相同，则扰动后解密结果仍为 0，据此判断命中交集。
    """
    target_value = 88
    dataset_values = [72, 88, 93, 88, 101]
    target_cipher = paillier_service.encrypt(target_value, public_key)
    dataset_ciphers = [paillier_service.encrypt(value, public_key) for value in dataset_values]

    comparison_rows = []
    matched_indexes = []

    for index, item in enumerate(dataset_ciphers, start=1):
        random_factor = random.randint(1000, 999999)
        encrypted_diff = target_cipher - item
        randomized_cipher = encrypted_diff * random_factor
        decrypted_randomized = paillier_service.decrypt(randomized_cipher, private_key)
        is_match = abs(float(decrypted_randomized)) < 1e-6

        if is_match:
            matched_indexes.append(index)

        comparison_rows.append({
            'index': index,
            'dataset_plaintext': dataset_values[index - 1],
            'target_ciphertext': _serialize_cipher(target_cipher),
            'dataset_ciphertext': _serialize_cipher(item),
            'random_factor': random_factor,
            'intersection_ciphertext': _serialize_cipher(randomized_cipher),
            'decrypted_randomized_result': _normalize_number(decrypted_randomized),
            'matched': is_match,
        })

    return {
        'key': 'privacy_intersection',
        'name': '隐私求交测试',
        'description': '验证在不暴露原始数据的前提下识别交集元素。',
        'expected': '当数据集元素与目标值相等时，扰动后的解密结果为 0。',
        'case_data': {
            'target_plaintext': target_value,
            'dataset_plaintexts': dataset_values,
            'comparison_rows': comparison_rows,
        },
        'result': {
            'matched_indexes': matched_indexes,
            'matched_values': [dataset_values[index - 1] for index in matched_indexes],
            'match_count': len(matched_indexes),
            'passed': matched_indexes == [2, 4],
        }
    }


def _build_test_payload():
    """
    统一构建系统测试结果。
    每次请求都会重新生成一套临时密钥并立即执行测试，保证页面显示的是本次真实运行产生的数据。
    """
    public_key, private_key = paillier_service.generate_keys()
    cases = [
        _build_encrypt_decrypt_case(public_key, private_key),
        _build_sum_case(public_key, private_key),
        _build_average_case(public_key, private_key),
        _build_privacy_intersection_case(public_key, private_key),
    ]

    return {
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'public_key': {
            'n': str(public_key.n),
            'bit_length': int(public_key.n.bit_length()),
        },
        'summary': {
            'total_cases': len(cases),
            'passed_cases': sum(1 for item in cases if item['result']['passed']),
            'failed_cases': sum(1 for item in cases if not item['result']['passed']),
            'all_passed': all(item['result']['passed'] for item in cases),
        },
        'cases': cases,
    }


@test_bp.route('/cases', methods=['GET'])
@jwt_required()
def get_test_case_templates():
    """
    返回系统测试功能说明和测试项目清单。
    页面首次加载时可先读取说明，再由用户主动触发真实测试。
    """
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404
    if current_user.role != 'admin':
        return jsonify({'error': 'Permission denied'}), 403

    return jsonify({
        'title': '系统测试说明',
        'description': '点击“执行真实测试”后，系统会现场生成 Paillier 密钥并输出真实密文过程。',
        'test_items': [
            '加解密测试',
            '密文求和测试',
            '密文求平均测试',
            '隐私求交测试',
        ],
    }), 200


@test_bp.route('/run', methods=['POST'])
@jwt_required()
def run_system_test():
    """
    执行系统测试。
    返回内容包含测试用例、密文原文、同态运算结果以及最终解密校验结果。
    """
    current_user = _get_current_user()
    if not current_user:
        return jsonify({'error': 'User not found'}), 404
    if current_user.role != 'admin':
        return jsonify({'error': 'Permission denied'}), 403

    try:
        return jsonify(_build_test_payload()), 200
    except Exception as exc:
        return jsonify({'error': str(exc)}), 500
