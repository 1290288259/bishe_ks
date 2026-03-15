from backend.app import app, db
from backend.models import User, Hospital, Doctor, EncryptedData, KeyPair

with app.app_context():
    # 删除所有表
    db.drop_all()
    # 创建所有表
    db.create_all()
    
    # 创建初始管理员账号
    from werkzeug.security import generate_password_hash
    admin = User(
        username='000000',
        password=generate_password_hash('123456'),
        role='admin'
    )
    db.session.add(admin)
    db.session.commit()
    print("Database reset successfully. Admin user created.")
