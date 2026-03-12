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
          <el-col :span="12">
            <el-card shadow="hover" class="entry-card" @click="$router.push('/hospital/users')">
              <div class="entry-content">
                <el-icon :size="40"><User /></el-icon>
                <h3>医生管理</h3>
                <p>管理本院医生账号与信息。</p>
              </div>
            </el-card>
          </el-col>
          <el-col :span="12">
            <el-card shadow="hover" class="entry-card" @click="$router.push('/statistics')">
              <div class="entry-content">
                <el-icon :size="40"><DataLine /></el-icon>
                <h3>本院统计</h3>
                <p>查看本院密文统计结果与年龄趋势。</p>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { DataLine, User } from '@element-plus/icons-vue'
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

.entry-card {
  cursor: pointer;
}

.entry-content {
  text-align: center;
}
</style>
