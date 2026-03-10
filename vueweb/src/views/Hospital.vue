<template>
  <div class="hospital-dashboard">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span>医院管理中心</span>
        </div>
      </template>
      <div class="text item">
        <el-row :gutter="20">
          <el-col :span="6">
            <el-card shadow="hover" @click="$router.push('/hospital/users')" style="cursor: pointer">
              <div style="text-align: center">
                <el-icon :size="40"><User /></el-icon>
                <h3>医生管理</h3>
                <p>管理本院医生账号</p>
              </div>
            </el-card>
          </el-col>
           <el-col :span="6">
             <el-card shadow="hover" style="cursor: not-allowed; opacity: 0.5;">
              <div style="text-align: center">
                <el-icon :size="40"><DataLine /></el-icon>
                <h3>本院统计</h3>
                <p>查看本院数据统计 (待开发)</p>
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
  name: 'HospitalDashboard'
}
</script>

<style scoped>
.hospital-dashboard {
  padding: 20px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
