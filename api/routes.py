from flask import Blueprint, jsonify, request
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from models import db, User, Hospital, Doctor, KeyPair
from service.Paillier import paillier_service

api_bp = Blueprint('api', __name__)

@api_bp.route('/test', methods=['GET'])
def test():
    return jsonify({'status': 'ok', 'message': 'API is working'})

# --- 用户认证相关接口 ---

@api_bp.route('/auth/register', methods=['POST'])
def register():
    """
    用户注册接口
    参数: username, password, role, [name, address, phone, level, department, title, hospital_id]
    注意: 医院注册时会自动生成密钥
    """
    data = request.get_json()
    
    username = data.get('username')
    password = data.get('password')
    role = data.get('role')
    
    if not username or not password or not role:
        return jsonify({'error': 'Missing required fields'}), 400
        
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'User already exists'}), 400
        
    hashed_password = generate_password_hash(password)
    
    new_user = User(
        username=username,
        password=hashed_password,
        role=role
    )
    
    try:
        db.session.add(new_user)
        db.session.flush() # 获取 user.id

        if role == 'hospital':
            # 创建医院信息
            if not data.get('name'):
                raise ValueError("Hospital name is required")
                
            new_hospital = Hospital(
                user_id=new_user.id,
                name=data.get('name'),
                address=data.get('address'),
                phone=data.get('phone'),
                level=data.get('level')
            )
            db.session.add(new_hospital)
            db.session.flush() # 获取 hospital.id
            
            # 自动生成密钥
            public_key, private_key = paillier_service.generate_keys()
            new_key_pair = KeyPair(
                hospital_id=new_hospital.id,
                public_key=paillier_service.serialize_public_key(public_key),
                private_key=paillier_service.serialize_private_key(private_key, public_key),
                is_active=True
            )
            db.session.add(new_key_pair)
            
        elif role == 'doctor':
            # 创建医生信息
            if not data.get('hospital_id'):
                raise ValueError("Doctor must belong to a hospital")
                
            new_doctor = Doctor(
                user_id=new_user.id,
                hospital_id=data.get('hospital_id'),
                name=data.get('name') or username,
                department=data.get('department'),
                title=data.get('title'),
                phone=data.get('phone')
            )
            db.session.add(new_doctor)
            
        elif role == 'admin':
            # 管理员不需要额外 profile
            pass
            
        db.session.commit()
        return jsonify({'message': 'User created successfully', 'user': new_user.to_dict()}), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@api_bp.route('/auth/login', methods=['POST'])
def login():
    """
    用户登录接口
    """
    data = request.get_json()
    
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'error': 'Missing username or password'}), 400
        
    user = User.query.filter_by(username=username).first()
    
    if not user or not check_password_hash(user.password, password):
        return jsonify({'error': 'Invalid username or password'}), 401
        
    # identity 必须是字符串
    access_token = create_access_token(identity=str(user.id), additional_claims={'role': user.role, 'username': user.username})
    
    return jsonify({
        'message': 'Login successful',
        'access_token': access_token,
        'user': user.to_dict()
    }), 200

@api_bp.route('/auth/me', methods=['GET'])
@jwt_required()
def get_current_user():
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
        
    return jsonify(user.to_dict()), 200

# --- 管理员接口 ---

@api_bp.route('/admin/hospitals', methods=['GET'])
@jwt_required()
def get_hospitals():
    """
    获取所有医院列表 (包含密钥状态)
    """
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    hospitals = Hospital.query.all()
    result = []
    for h in hospitals:
        h_data = h.to_dict()
        h_data['user'] = {'id': h.user.id, 'username': h.user.username}
        # 附加密钥信息
        active_key = KeyPair.query.filter_by(hospital_id=h.id, is_active=True).first()
        if active_key:
            h_data['public_key'] = active_key.public_key
        result.append(h_data)
        
    return jsonify(result), 200

@api_bp.route('/admin/hospitals', methods=['POST'])
@jwt_required()
def create_hospital():
    """
    管理员创建医院
    """
    # 复用 register 逻辑，或者单独写
    # 这里为了简单，直接复用 register 逻辑，但要包装 request
    # 由于 register 依赖 request.get_json()，这里直接调用逻辑比较麻烦
    # 所以单独实现
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    data = request.get_json()
    # 构造注册数据
    data['role'] = 'hospital'
    
    # ... (代码重复，实际项目中应该提取 service 层)
    # 这里为了快速实现，简化处理
    username = data.get('username')
    password = data.get('password')
    
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'User already exists'}), 400
        
    try:
        new_user = User(username=username, password=generate_password_hash(password), role='hospital')
        db.session.add(new_user)
        db.session.flush()
        
        new_hospital = Hospital(
            user_id=new_user.id,
            name=data.get('name'),
            address=data.get('address'),
            phone=data.get('phone'),
            level=data.get('level')
        )
        db.session.add(new_hospital)
        db.session.flush()
        
        # 生成密钥
        public_key, private_key = paillier_service.generate_keys()
        new_key_pair = KeyPair(
            hospital_id=new_hospital.id,
            public_key=paillier_service.serialize_public_key(public_key),
            private_key=paillier_service.serialize_private_key(private_key, public_key),
            is_active=True
        )
        db.session.add(new_key_pair)
        
        db.session.commit()
        return jsonify({'message': 'Hospital created', 'hospital': new_hospital.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@api_bp.route('/admin/hospitals/<int:hospital_id>', methods=['PUT'])
@jwt_required()
def update_hospital(hospital_id):
    """
    更新医院信息
    """
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    hospital = Hospital.query.get(hospital_id)
    if not hospital:
        return jsonify({'error': 'Hospital not found'}), 404
        
    data = request.get_json()
    
    try:
        # 更新 User 表信息
        if data.get('username'):
            existing_user = User.query.filter_by(username=data.get('username')).first()
            if existing_user and existing_user.id != hospital.user_id:
                return jsonify({'error': 'Username already exists'}), 400
            hospital.user.username = data.get('username')
            
        if data.get('password'):
            hospital.user.password = generate_password_hash(data.get('password'))
            
        # 更新 Hospital 表信息
        if data.get('name'):
            hospital.name = data.get('name')
        if data.get('address'):
            hospital.address = data.get('address')
        if data.get('phone'):
            hospital.phone = data.get('phone')
        if data.get('level'):
            hospital.level = data.get('level')
            
        db.session.commit()
        return jsonify({'message': 'Hospital updated', 'hospital': hospital.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@api_bp.route('/admin/hospitals/<int:hospital_id>', methods=['DELETE'])
@jwt_required()
def delete_hospital(hospital_id):
    """
    删除医院
    """
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    hospital = Hospital.query.get(hospital_id)
    if not hospital:
        return jsonify({'error': 'Hospital not found'}), 404
        
    try:
        # 删除 User (级联删除 Hospital)
        db.session.delete(hospital.user)
        db.session.commit()
        return jsonify({'message': 'Hospital deleted'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@api_bp.route('/admin/hospitals/<int:hospital_id>/keys', methods=['POST'])
@jwt_required()
def regenerate_keys(hospital_id):
    """
    重置医院密钥
    """
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    hospital = Hospital.query.get(hospital_id)
    if not hospital:
        return jsonify({'error': 'Hospital not found'}), 404
        
    try:
        # 将旧密钥标记为不活跃
        old_keys = KeyPair.query.filter_by(hospital_id=hospital.id, is_active=True).all()
        for k in old_keys:
            k.is_active = False
            
        # 生成新密钥
        public_key, private_key = paillier_service.generate_keys()
        new_key_pair = KeyPair(
            hospital_id=hospital.id,
            public_key=paillier_service.serialize_public_key(public_key),
            private_key=paillier_service.serialize_private_key(private_key, public_key),
            is_active=True
        )
        db.session.add(new_key_pair)
        db.session.commit()
        return jsonify({'message': 'Keys regenerated', 'public_key': new_key_pair.public_key}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@api_bp.route('/admin/doctors', methods=['GET'])
@jwt_required()
def get_all_doctors():
    """
    获取所有医生，支持按医院ID筛选
    参数: hospital_id (可选)
    """
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    hospital_id = request.args.get('hospital_id')
    
    if hospital_id:
        doctors = Doctor.query.filter_by(hospital_id=hospital_id).all()
    else:
        doctors = Doctor.query.all()
        
    result = []
    for d in doctors:
        d_data = d.to_dict()
        d_data['user'] = {'id': d.user.id, 'username': d.user.username}
        result.append(d_data)
    return jsonify(result), 200

@api_bp.route('/admin/doctors', methods=['POST'])
@jwt_required()
def create_doctor():
    """
    管理员创建医生
    """
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    hospital_id = data.get('hospital_id')
    
    if not username or not password or not hospital_id:
        return jsonify({'error': 'Missing required fields'}), 400
        
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already exists'}), 400
        
    try:
        new_user = User(username=username, password=generate_password_hash(password), role='doctor')
        db.session.add(new_user)
        db.session.flush()
        
        new_doctor = Doctor(
            user_id=new_user.id,
            hospital_id=hospital_id,
            name=data.get('name') or username,
            department=data.get('department'),
            title=data.get('title'),
            phone=data.get('phone')
        )
        db.session.add(new_doctor)
        db.session.commit()
        return jsonify({'message': 'Doctor created', 'doctor': new_doctor.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@api_bp.route('/admin/doctors/<int:doctor_id>', methods=['PUT'])
@jwt_required()
def update_doctor(doctor_id):
    """
    更新医生信息
    """
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    doctor = Doctor.query.get(doctor_id)
    if not doctor:
        return jsonify({'error': 'Doctor not found'}), 404
        
    data = request.get_json()
    
    try:
        # 更新 User 表
        if data.get('username'):
            existing_user = User.query.filter_by(username=data.get('username')).first()
            if existing_user and existing_user.id != doctor.user_id:
                return jsonify({'error': 'Username already exists'}), 400
            doctor.user.username = data.get('username')
            
        if data.get('password'):
            doctor.user.password = generate_password_hash(data.get('password'))
            
        # 更新 Doctor 表
        if data.get('name'):
            doctor.name = data.get('name')
        if data.get('department'):
            doctor.department = data.get('department')
        if data.get('title'):
            doctor.title = data.get('title')
        if data.get('phone'):
            doctor.phone = data.get('phone')
        if data.get('hospital_id'):
            doctor.hospital_id = data.get('hospital_id')
            
        db.session.commit()
        return jsonify({'message': 'Doctor updated', 'doctor': doctor.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@api_bp.route('/admin/doctors/<int:doctor_id>', methods=['DELETE'])
@jwt_required()
def delete_doctor(doctor_id):
    """
    删除医生
    """
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    doctor = Doctor.query.get(doctor_id)
    if not doctor:
        return jsonify({'error': 'Doctor not found'}), 404
        
    try:
        db.session.delete(doctor.user) # 级联删除
        db.session.commit()
        return jsonify({'message': 'Doctor deleted'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# --- 医院接口 ---

@api_bp.route('/hospital/users', methods=['GET'])
@jwt_required()
def get_hospital_doctors():
    """
    获取本院医生
    """
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'hospital':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    if not current_user.hospital_profile:
         return jsonify({'error': 'Hospital profile not found'}), 404
         
    doctors = Doctor.query.filter_by(hospital_id=current_user.hospital_profile.id).all()
    return jsonify([d.to_dict() for d in doctors]), 200

@api_bp.route('/hospital/users', methods=['POST'])
@jwt_required()
def create_hospital_doctor():
    """
    创建本院医生
    """
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'hospital':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    if not current_user.hospital_profile:
         return jsonify({'error': 'Hospital profile not found'}), 404
         
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already exists'}), 400
        
    try:
        new_user = User(username=username, password=generate_password_hash(password), role='doctor')
        db.session.add(new_user)
        db.session.flush()
        
        new_doctor = Doctor(
            user_id=new_user.id,
            hospital_id=current_user.hospital_profile.id,
            name=data.get('name') or username,
            department=data.get('department'),
            title=data.get('title'),
            phone=data.get('phone')
        )
        db.session.add(new_doctor)
        db.session.commit()
        return jsonify({'message': 'Doctor created', 'doctor': new_doctor.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@api_bp.route('/hospital/users/<int:doctor_id>', methods=['DELETE'])
@jwt_required()
def delete_hospital_doctor(doctor_id):
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    if not current_user or current_user.role != 'hospital':
        return jsonify({'error': 'Unauthorized access'}), 403
        
    doctor = Doctor.query.get(doctor_id)
    if not doctor:
        return jsonify({'error': 'Doctor not found'}), 404
        
    if doctor.hospital_id != current_user.hospital_profile.id:
        return jsonify({'error': 'Permission denied'}), 403
        
    try:
        # 删除关联的 User (cascade 会处理 profile)
        user = User.query.get(doctor.user_id)
        db.session.delete(user)
        db.session.commit()
        return jsonify({'message': 'Doctor deleted'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
