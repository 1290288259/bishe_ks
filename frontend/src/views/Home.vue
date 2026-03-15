<template>
  <div class="dashboard-container">
    <div class="profile-card-wrapper">
      <el-card class="profile-card" shadow="hover">
        <template #header>
          <div class="card-header">
            <span class="header-title">
              <el-icon class="header-icon"><User /></el-icon> 个人资料卡
            </span>
          </div>
        </template>
        
        <div class="profile-content">
          <div class="avatar-section">
            <div class="avatar-circle">
              <el-icon :size="40" color="#fff"><UserFilled /></el-icon>
            </div>
            <h3 class="username">{{ userStore.username }}</h3>
            <el-tag type="success" size="small" effect="plain" round class="status-tag">在线</el-tag>
          </div>
          
          <div class="info-section">
            <el-descriptions :column="1" border class="info-table">
              <el-descriptions-item label="账号ID" label-class-name="info-label" class-name="info-content">
                {{ userStore.user?.id || '-' }}
              </el-descriptions-item>
              <el-descriptions-item label="用户名" label-class-name="info-label" class-name="info-content">
                {{ userStore.username }}
              </el-descriptions-item>
              <el-descriptions-item label="联系电话" label-class-name="info-label" class-name="info-content">
                12345678910
              </el-descriptions-item>
              <el-descriptions-item label="联系地址" label-class-name="info-label" class-name="info-content">
                {{ userStore.user?.hospital_name || userStore.user?.department || '暂无详细地址' }}
              </el-descriptions-item>
              <el-descriptions-item label="权限等级" label-class-name="info-label" class-name="info-content">
                <el-tag size="small" effect="light">{{ roleName }}</el-tag>
              </el-descriptions-item>
            </el-descriptions>
          </div>
          
          <div class="action-section">
            <el-button type="primary" icon="Edit" round class="edit-btn">编辑资料</el-button>
          </div>
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useUserStore } from '../store/user'
import { User, UserFilled } from '@element-plus/icons-vue'

const userStore = useUserStore()

const roleName = computed(() => {
  const map = {
    'admin': '管理员',
    'hospital': '医院',
    'doctor': '医生'
  }
  return map[userStore.userRole] || userStore.userRole
})
</script>

<style scoped>
.dashboard-container {
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding-top: 40px;
  height: 100%;
}

.profile-card-wrapper {
  width: 100%;
  max-width: 500px;
}

.profile-card {
  border-radius: 8px;
  border: none;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.card-header {
  text-align: center;
  padding: 10px 0;
}

.header-title {
  font-size: 16px;
  font-weight: 600;
  color: #409EFF;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.profile-content {
  padding: 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.avatar-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 30px;
}

.avatar-circle {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  background-color: #409EFF;
  display: flex;
  justify-content: center;
  align-items: center;
  box-shadow: 0 4px 10px rgba(64, 158, 255, 0.3);
  margin-bottom: 15px;
}

.username {
  font-size: 20px;
  color: #303133;
  margin: 0 0 8px;
}

.status-tag {
  padding: 0 12px;
}

.info-section {
  width: 100%;
  margin-bottom: 30px;
}

.info-table :deep(.info-label) {
  width: 100px;
  background-color: #f5f7fa;
  color: #606266;
  text-align: center;
}

.info-table :deep(.info-content) {
  background-color: #fff;
  color: #303133;
}

.action-section {
  width: 100%;
  text-align: center;
}

.edit-btn {
  width: 160px;
  height: 40px;
  background-color: #409EFF;
  border: none;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.3);
  transition: all 0.3s;
}

.edit-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(64, 158, 255, 0.4);
}
</style>
