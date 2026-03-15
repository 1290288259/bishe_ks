from flask import Blueprint
from .auth import auth_bp
from .analysis import analysis_bp
from .data import data_bp
from .user import user_bp
from .statistics import statistics_bp
from .test import test_bp

api_bp = Blueprint('api', __name__)

# 注册子蓝图

# 用户认证接口: /api/auth/...
api_bp.register_blueprint(auth_bp, url_prefix='/auth')

# 数据管理接口: /api/data/...
api_bp.register_blueprint(data_bp, url_prefix='/data')

# 数据分析接口: /api/analysis/...
api_bp.register_blueprint(analysis_bp, url_prefix='/analysis')

# 用户管理接口: /api/admin/... 和 /api/hospital/...
# user_bp 内部定义了 /admin 和 /hospital 前缀
api_bp.register_blueprint(user_bp, url_prefix='')

# 数据统计接口: /api/statistics/...
api_bp.register_blueprint(statistics_bp, url_prefix='/statistics')

# 系统测试接口: /api/test/...
api_bp.register_blueprint(test_bp, url_prefix='/test')
