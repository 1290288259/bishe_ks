<template>
  <div class="doctor-dashboard">
    <h1>医生工作台</h1>
    <p>这里是医生的工作界面</p>
    <!-- 数据上传、隐私求交等功能 -->
    <el-button type="primary" @click="$router.push('/')">返回首页</el-button>
  </div>
</template>

<script>
export default {
  name: 'DoctorDashboard'
}
</script>
