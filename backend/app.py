from pathlib import Path
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv
import os
import pymysql

# 加载环境变量
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

# 初始化 Flask 应用
app = Flask(__name__)
app.url_map.strict_slashes = False
CORS(app) # 允许跨域

# 数据库连接参数
DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', '123456')
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_NAME = os.getenv('DB_NAME', 'bishe_ks')

# 数据库配置
app.config['SQLALCHEMY_DATABASE_URI'] = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,
    'pool_recycle': 3600,
}
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev_secret_key')
app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', 'jwt_secret_key')  # Change this!

# 初始化 JWT
jwt = JWTManager(app)

@jwt.expired_token_loader
def expired_token_callback(jwt_header, jwt_payload):
    return jsonify({"error": "Token has expired", "code": "token_expired"}), 401

@jwt.invalid_token_loader
def invalid_token_callback(error):
    print(f"Invalid Token Error: {error}") # Debug print
    return jsonify({"error": "Invalid token", "details": error}), 422

@jwt.unauthorized_loader
def missing_token_callback(error):
    return jsonify({"error": "Request does not contain an access token", "details": error}), 401

# 绑定数据库
from backend.models import db
db.init_app(app)

@app.before_request
def log_request_info():
    if request.path.startswith('/api'):
        print(f"Headers: {request.headers}")
        print(f"Body: {request.get_data()}")

# 注册蓝图
from backend.api import api_bp
app.register_blueprint(api_bp, url_prefix='/api')

@app.route('/')
def index():
    return "Medical Privacy System API is running"

def init_db():
    """初始化数据库和表"""
    # 尝试连接 MySQL 服务器并创建数据库（如果不存在）
    try:
        conn = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD)
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME} DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        print(f"Database '{DB_NAME}' created or already exists.")
        conn.close()
    except Exception as e:
        print(f"Error creating database: {e}")
        return

    # 创建表
    with app.app_context():
        db.create_all()
        print("Initialized the database tables.")

if __name__ == '__main__':
    # 如果作为脚本直接运行，可以带参数
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == 'init':
        init_db()
    else:
        print("Starting Flask server on port 5000...")
        app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)
