from flask import Blueprint, jsonify, request
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from backend.models import db, User, Hospital, Doctor, KeyPair
from backend.service.Paillier import paillier_service

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/hospitals', methods=['GET'])
def get_register_hospitals():
    """
    获取注册页可选医院列表。
    """
    hospitals = Hospital.query.order_by(Hospital.id.asc()).all()
    return jsonify([
        {
            'hospital_id': hospital.id,
            'name': hospital.name
        }
        for hospital in hospitals
    ]), 200

@auth_bp.route('/register', methods=['POST'])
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

            hospital = Hospital.query.get(data.get('hospital_id'))
            if not hospital:
                raise ValueError("Hospital not found")
                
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
        
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@auth_bp.route('/login', methods=['POST'])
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

@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def get_current_user():
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
        
    return jsonify(user.to_dict()), 200
