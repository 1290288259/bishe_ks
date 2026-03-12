from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    """
    用户基础模型
    仅包含登录认证信息
    """
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False) # 存储哈希后的密码
    role = db.Column(db.String(20), nullable=False) # 'admin', 'hospital', 'doctor'
    
    # 关联信息 (One-to-One)
    hospital_profile = db.relationship('Hospital', backref='user', uselist=False, cascade="all, delete-orphan")
    doctor_profile = db.relationship('Doctor', backref='user', uselist=False, cascade="all, delete-orphan")

    def to_dict(self):
        base_info = {
            'id': self.id,
            'username': self.username,
            'role': self.role
        }
        if self.role == 'hospital' and self.hospital_profile:
            base_info.update(self.hospital_profile.to_dict())
        elif self.role == 'doctor' and self.doctor_profile:
            base_info.update(self.doctor_profile.to_dict())
        return base_info

class Hospital(db.Model):
    """
    医院详细信息表
    """
    __tablename__ = 'hospital'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), unique=True, nullable=False)
    
    name = db.Column(db.String(100), nullable=False) # 医院名称
    address = db.Column(db.String(200))              # 地址
    phone = db.Column(db.String(20))                 # 联系电话
    level = db.Column(db.String(50))                 # 医院等级
    
    # 关联密钥 (One-to-Many, 但通常只有一个 active 的)
    keys = db.relationship('KeyPair', backref='hospital', lazy=True, cascade="all, delete-orphan")
    # 关联医生 (One-to-Many)
    doctors = db.relationship('Doctor', backref='hospital', lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        return {
            'hospital_id': self.id, # 区分 user_id
            'name': self.name,
            'address': self.address,
            'phone': self.phone,
            'level': self.level,
            'has_keys': len(self.keys) > 0
        }

class Doctor(db.Model):
    """
    医生详细信息表
    """
    __tablename__ = 'doctor'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), unique=True, nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'), nullable=False)
    
    name = db.Column(db.String(50))       # 真实姓名
    department = db.Column(db.String(100)) # 科室
    title = db.Column(db.String(50))      # 职称
    phone = db.Column(db.String(20))      # 联系电话
    
    # 关联数据记录
    data_records = db.relationship('EncryptedData', backref='doctor', lazy=True)

    def to_dict(self):
        return {
            'id': self.id, # 对应前端的 scope.row.id
            'doctor_id': self.id,
            'user_id': self.user_id,
            'username': self.user.username if self.user else None,
            'hospital_id': self.hospital_id,
            'hospital_name': Hospital.query.get(self.hospital_id).name if Hospital.query.get(self.hospital_id) else None,
            'name': self.name,
            'department': self.department,
            'title': self.title,
            'phone': self.phone
        }

class EncryptedData(db.Model):
    """
    加密医疗数据表
    对应数据库中的 encrypt_shuju 表
    """
    __tablename__ = 'encrypt_shuju'
    id = db.Column(db.BigInteger, primary_key=True)
    
    # 业务字段 (密文 TEXT)
    cirrhosis = db.Column(db.Text)
    age = db.Column(db.Text)
    sex = db.Column(db.Text)
    cholesterol = db.Column(db.Text)
    triglyceride = db.Column(db.Text)
    HDL = db.Column(db.Text)
    LDL = db.Column(db.Text)
    PathDiagNum = db.Column(db.Text)
    BMI = db.Column(db.Text)
    ALT = db.Column(db.Text)
    AST = db.Column(db.Text)
    glucose = db.Column(db.Text)
    
    # 归属字段
    group_id = db.Column(db.Integer) # 对应 hospital_id
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=True) # 对应医生 ID，可为空
    key_id = db.Column(db.Integer, db.ForeignKey('key_pair.id'), nullable=True) # 对应加密使用的密钥 ID
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'group_id': self.group_id,
            'doctor_id': self.doctor_id,
            'key_id': self.key_id,
            'cirrhosis': self.cirrhosis,
            'age': self.age,
            'sex': self.sex,
            'cholesterol': self.cholesterol,
            'triglyceride': self.triglyceride,
            'HDL': self.HDL,
            'LDL': self.LDL,
            'PathDiagNum': self.PathDiagNum,
            'BMI': self.BMI,
            'ALT': self.ALT,
            'AST': self.AST,
            'glucose': self.glucose,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

class KeyPair(db.Model):
    """
    密钥对表
    存储 Paillier 公钥和私钥
    绑定到医院
    """
    __tablename__ = 'key_pair'
    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'), nullable=False) # 关联到医院
    
    # 密钥内容 (JSON 序列化存储)
    public_key = db.Column(db.Text, nullable=False)
    private_key = db.Column(db.Text, nullable=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True) # 是否为当前使用的密钥

    def to_dict(self):
        return {
            'id': self.id,
            'hospital_id': self.hospital_id,
            'public_key': self.public_key,
            # 私钥仅在特定授权下可见
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'is_active': self.is_active
        }


class HospitalComparisonStat(db.Model):
    """
    ??????????
    ???????????????? BMI ????????????????????????
    """
    __tablename__ = 'hospital_comparison_stat'
    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.Integer, unique=True, nullable=False)
    record_count = db.Column(db.Integer, default=0)
    doctor_count = db.Column(db.Integer, default=0)
    avg_age = db.Column(db.Float)
    avg_bmi = db.Column(db.Float)
    age_encrypted_sum_payload = db.Column(db.Text)
    bmi_encrypted_sum_payload = db.Column(db.Text)
    calculated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            'hospital_id': self.hospital_id,
            'hospital_name': Hospital.query.get(self.hospital_id).name if Hospital.query.get(self.hospital_id) else None,
            'record_count': self.record_count,
            'doctor_count': self.doctor_count,
            'avg_age': self.avg_age,
            'avg_bmi': self.avg_bmi,
            'age_encrypted_sum_payload': self.age_encrypted_sum_payload,
            'bmi_encrypted_sum_payload': self.bmi_encrypted_sum_payload,
            'calculated_at': self.calculated_at.strftime('%Y-%m-%d %H:%M:%S') if self.calculated_at else None,
        }


class MetricAverageStat(db.Model):
    """
    ???????????
    ?????????????????????????????????????
    """
    __tablename__ = 'metric_average_stat'
    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.Integer, nullable=False, index=True)
    field_name = db.Column(db.String(50), nullable=False)
    field_label = db.Column(db.String(100), nullable=False)
    sample_count = db.Column(db.Integer, default=0)
    plaintext_average = db.Column(db.Float)
    homomorphic_average = db.Column(db.Float)
    difference = db.Column(db.Float)
    encrypted_sum_payload = db.Column(db.Text)
    calculated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            'hospital_id': self.hospital_id,
            'field': self.field_name,
            'label': self.field_label,
            'count': self.sample_count,
            'plaintext_average': self.plaintext_average,
            'homomorphic_average': self.homomorphic_average,
            'difference': self.difference,
            'encrypted_sum_payload': self.encrypted_sum_payload,
            'calculated_at': self.calculated_at.strftime('%Y-%m-%d %H:%M:%S') if self.calculated_at else None,
        }


class AgeMetricTrendStat(db.Model):
    """
    ????????????
    ??????????????????????????????
    """
    __tablename__ = 'age_metric_trend_stat'
    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.Integer, nullable=False, index=True)
    field_name = db.Column(db.String(50), nullable=False)
    field_label = db.Column(db.String(100), nullable=False)
    bucket_label = db.Column(db.String(20), nullable=False)
    sort_order = db.Column(db.Integer, nullable=False)
    record_count = db.Column(db.Integer, default=0)
    metric_average = db.Column(db.Float)
    encrypted_sum_payload = db.Column(db.Text)
    calculated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            'hospital_id': self.hospital_id,
            'field': self.field_name,
            'label': self.field_label,
            'bucket_label': self.bucket_label,
            'count': self.record_count,
            'metric_average': self.metric_average,
            'encrypted_sum_payload': self.encrypted_sum_payload,
            'calculated_at': self.calculated_at.strftime('%Y-%m-%d %H:%M:%S') if self.calculated_at else None,
        }
