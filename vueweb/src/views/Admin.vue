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
          <el-col :span="6">
            <el-card shadow="hover" @click="$router.push('/admin/users')" style="cursor: pointer">
              <div style="text-align: center">
                <el-icon :size="40"><User /></el-icon>
                <h3>用户管理</h3>
                <p>管理所有用户账号</p>
              </div>
            </el-card>
          </el-col>
          <!-- 其他功能入口预留 -->
          <el-col :span="6">
             <el-card shadow="hover" style="cursor: not-allowed; opacity: 0.5;">
              <div style="text-align: center">
                <el-icon :size="40"><Key /></el-icon>
                <h3>密钥管理</h3>
                <p>生成与分发密钥 (待开发)</p>
              </div>
            </el-card>
          </el-col>
           <el-col :span="6">
             <el-card shadow="hover" style="cursor: not-allowed; opacity: 0.5;">
              <div style="text-align: center">
                <el-icon :size="40"><DataLine /></el-icon>
                <h3>数据统计</h3>
                <p>查看全院统计数据 (待开发)</p>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </div>
    </el-card>
  </div>
</template>

<script>
export default {
  name: 'AdminDashboard'
}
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
</style>
