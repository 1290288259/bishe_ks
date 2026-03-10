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
            'hospital_name': self.hospital.name if self.hospital else None,
            'name': self.name,
            'department': self.department,
            'title': self.title,
            'phone': self.phone
        }

class EncryptedData(db.Model):
    """
    加密医疗数据表
    存储加密后的年龄和指标数据
    """
    __tablename__ = 'encrypted_data'
    id = db.Column(db.Integer, primary_key=True)
    
    # 数据归属
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    # 冗余存储 hospital_id 方便查询，或者通过 doctor 关联查询
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'), nullable=False) 
    
    # 加密数据 (存储为字符串形式的大整数)
    age_enc = db.Column(db.Text, nullable=False)      # 加密后的年龄
    indicator_enc = db.Column(db.Text, nullable=False) # 加密后的健康指标
    
    # 备注或描述
    description = db.Column(db.String(200))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'doctor_id': self.doctor_id,
            'hospital_id': self.hospital_id,
            'age_enc': self.age_enc, 
            'indicator_enc': self.indicator_enc,
            'description': self.description,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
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
