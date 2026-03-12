<template>
  <div class="admin-dashboard">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span>管理员控制台</span>
        </div>
      </template>
      <div class="text item">
        <el-row :gutter="20">
          <el-col :span="8">
            <el-card shadow="hover" class="entry-card" @click="$router.push('/admin/users')">
              <div class="entry-content">
                <el-icon :size="40"><User /></el-icon>
                <h3>用户管理</h3>
                <p>统一管理医生账号与基础信息。</p>
              </div>
            </el-card>
          </el-col>
          <el-col :span="8">
            <el-card shadow="hover" class="entry-card disabled-card">
              <div class="entry-content">
                <el-icon :size="40"><Key /></el-icon>
                <h3>密钥管理</h3>
                <p>密钥轮换与分发入口保留中。</p>
              </div>
            </el-card>
          </el-col>
          <el-col :span="8">
            <el-card shadow="hover" class="entry-card" @click="$router.push('/statistics')">
              <div class="entry-content">
                <el-icon :size="40"><DataLine /></el-icon>
                <h3>数据统计</h3>
                <p>查看医院对比、密文平均值和年龄趋势。</p>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { DataLine, Key, User } from '@element-plus/icons-vue'
</script>

<style scoped>
.admin-dashboard {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.entry-card {
  cursor: pointer;
}

.entry-content {
  text-align: center;
}

.disabled-card {
  cursor: not-allowed;
  opacity: 0.6;
}
</style>
