import unittest
from datetime import datetime, timedelta, timezone

from flask import Flask
from flask_jwt_extended import JWTManager, create_access_token
from werkzeug.security import generate_password_hash

from backend.api.data import data_bp
from backend.models import db, Doctor, EncryptedData, Hospital, KeyPair, User
from backend.service.Paillier import paillier_service


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class DataKeyBindingTestCase(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config.update(
            TESTING=True,
            SQLALCHEMY_DATABASE_URI='sqlite:///:memory:',
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
            JWT_SECRET_KEY='test-secret-key-with-enough-length-123456',
        )

        db.init_app(self.app)
        JWTManager(self.app)
        self.app.register_blueprint(data_bp, url_prefix='/api/data')
        self.client = self.app.test_client()

        with self.app.app_context():
            db.create_all()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def _create_hospital_user(self, username='hospital_user'):
        user = User(
            username=username,
            password=generate_password_hash('123456'),
            role='hospital',
        )
        db.session.add(user)
        db.session.flush()

        hospital = Hospital(
            user_id=user.id,
            name=f'{username}_hospital',
        )
        db.session.add(hospital)
        db.session.flush()
        return user, hospital

    def _create_key_pair(self, hospital_id, created_at, is_active=True):
        public_key, private_key = paillier_service.generate_keys()
        key_pair = KeyPair(
            hospital_id=hospital_id,
            public_key=paillier_service.serialize_public_key(public_key),
            private_key=paillier_service.serialize_private_key(private_key, public_key),
            is_active=is_active,
            created_at=created_at,
        )
        db.session.add(key_pair)
        db.session.flush()
        return key_pair, public_key

    def _create_token(self, user_id, role, username):
        with self.app.app_context():
            return create_access_token(
                identity=str(user_id),
                additional_claims={'role': role, 'username': username},
            )

    def _encrypt_value(self, value, public_key):
        encrypted_object = paillier_service.encrypt(value, public_key)
        return paillier_service.serialize_encrypted_number(encrypted_object)

    def test_add_data_binds_active_key_and_decrypts_successfully(self):
        with self.app.app_context():
            hospital_user, hospital = self._create_hospital_user('bind_key_hospital')
            key_pair, _ = self._create_key_pair(hospital.id, created_at=_utcnow(), is_active=True)
            hospital_user_id = hospital_user.id
            hospital_username = hospital_user.username
            key_pair_id = key_pair.id
            db.session.commit()

        token = self._create_token(hospital_user_id, 'hospital', hospital_username)

        response = self.client.post(
            '/api/data/',
            headers={'Authorization': f'Bearer {token}'},
            json={
                'age': 32,
                'BMI': 21.5,
                'glucose': 88.8,
            },
        )

        self.assertEqual(response.status_code, 201)
        payload = response.get_json()
        self.assertEqual(payload['key_id'], key_pair_id)

        with self.app.app_context():
            record = EncryptedData.query.get(payload['id'])
            self.assertIsNotNone(record)
            self.assertEqual(record.key_id, key_pair_id)

        decrypt_response = self.client.post(
            '/api/data/decrypt',
            headers={'Authorization': f'Bearer {token}'},
            json={'data_id': payload['id']},
        )
        self.assertEqual(decrypt_response.status_code, 200)
        decrypt_payload = decrypt_response.get_json()
        self.assertEqual(decrypt_payload['key_id'], key_pair_id)
        self.assertEqual(decrypt_payload['decrypted_data']['age'], 32)
        self.assertEqual(decrypt_payload['decrypted_data']['BMI'], 21.5)
        self.assertEqual(decrypt_payload['decrypted_data']['glucose'], 88.8)

    def test_update_uses_record_bound_key_after_rotation(self):
        with self.app.app_context():
            hospital_user, hospital = self._create_hospital_user('rotate_key_hospital')
            old_time = _utcnow() - timedelta(days=2)
            new_time = _utcnow() - timedelta(days=1)
            old_key_pair, old_public_key = self._create_key_pair(hospital.id, created_at=old_time, is_active=False)
            self._create_key_pair(hospital.id, created_at=new_time, is_active=True)

            old_key_id = old_key_pair.id
            hospital_user_id = hospital_user.id
            hospital_username = hospital_user.username

            record = EncryptedData(
                id=1,
                group_id=hospital.id,
                doctor_id=None,
                key_id=old_key_id,
                age=self._encrypt_value(40, old_public_key),
                BMI=self._encrypt_value(22, old_public_key),
                created_at=old_time + timedelta(hours=1),
            )
            db.session.add(record)
            db.session.commit()

        token = self._create_token(hospital_user_id, 'hospital', hospital_username)

        update_response = self.client.put(
            '/api/data/1',
            headers={'Authorization': f'Bearer {token}'},
            json={'glucose': 99},
        )
        self.assertEqual(update_response.status_code, 200)
        self.assertEqual(update_response.get_json()['key_id'], old_key_id)

        decrypt_response = self.client.post(
            '/api/data/decrypt',
            headers={'Authorization': f'Bearer {token}'},
            json={'data_id': 1},
        )
        self.assertEqual(decrypt_response.status_code, 200)
        decrypt_payload = decrypt_response.get_json()
        self.assertEqual(decrypt_payload['key_id'], old_key_id)
        self.assertEqual(decrypt_payload['decrypted_data']['age'], 40)
        self.assertEqual(decrypt_payload['decrypted_data']['BMI'], 22)
        self.assertEqual(decrypt_payload['decrypted_data']['glucose'], 99)

        with self.app.app_context():
            record = EncryptedData.query.get(1)
            self.assertEqual(record.key_id, old_key_id)

    def test_decrypt_repairs_missing_key_id_for_legacy_record(self):
        with self.app.app_context():
            hospital_user, hospital = self._create_hospital_user('legacy_key_hospital')
            old_time = _utcnow() - timedelta(days=3)
            record_time = _utcnow() - timedelta(days=2)
            new_time = _utcnow() - timedelta(days=1)

            old_key_pair, old_public_key = self._create_key_pair(hospital.id, created_at=old_time, is_active=False)
            self._create_key_pair(hospital.id, created_at=new_time, is_active=True)

            old_key_id = old_key_pair.id
            hospital_user_id = hospital_user.id
            hospital_username = hospital_user.username

            legacy_record = EncryptedData(
                id=1,
                group_id=hospital.id,
                doctor_id=None,
                key_id=None,
                age=self._encrypt_value(56, old_public_key),
                glucose=self._encrypt_value(101.5, old_public_key),
                created_at=record_time,
            )
            db.session.add(legacy_record)
            db.session.commit()

        token = self._create_token(hospital_user_id, 'hospital', hospital_username)

        decrypt_response = self.client.post(
            '/api/data/decrypt',
            headers={'Authorization': f'Bearer {token}'},
            json={'data_id': 1},
        )
        self.assertEqual(decrypt_response.status_code, 200)
        decrypt_payload = decrypt_response.get_json()
        self.assertEqual(decrypt_payload['key_id'], old_key_id)
        self.assertEqual(decrypt_payload['decrypted_data']['age'], 56)
        self.assertEqual(decrypt_payload['decrypted_data']['glucose'], 101.5)

        with self.app.app_context():
            record = EncryptedData.query.get(1)
            self.assertEqual(record.key_id, old_key_id)


if __name__ == '__main__':
    unittest.main()
