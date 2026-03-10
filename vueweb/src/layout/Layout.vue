<template>
  <el-container class="layout-container">
    <!-- 侧边栏 -->
    <el-aside width="200px" class="aside">
      <div class="logo">
        <el-icon :size="24" color="#409EFF"><Monitor /></el-icon>
        <span class="system-name">医疗分析平台</span>
      </div>
      <el-menu
        :default-active="activeMenu"
        class="el-menu-vertical"
        router
        background-color="#ffffff"
        text-color="#303133"
        active-text-color="#409EFF"
      >
        <!-- 公共菜单 -->
        <el-menu-item index="/">
          <el-icon><HomeFilled /></el-icon>
          <span>首页</span>
        </el-menu-item>

        <!-- 管理员可见 -->
        <el-menu-item index="/admin" v-if="userRole === 'admin'">
          <el-icon><Odometer /></el-icon>
          <span>控制台</span>
        </el-menu-item>
        
        <el-menu-item index="/admin/hospitals" v-if="userRole === 'admin'">
          <el-icon><OfficeBuilding /></el-icon>
          <span>医院管理</span>
        </el-menu-item>
        
        <el-menu-item index="/admin/users" v-if="userRole === 'admin'">
          <el-icon><User /></el-icon>
          <span>医生管理</span>
        </el-menu-item>

        <!-- 医院可见 - 用户管理(医生) -->
        <el-menu-item index="/hospital/users" v-if="userRole === 'hospital'">
          <el-icon><User /></el-icon>
          <span>用户管理</span>
        </el-menu-item>
        
        <!-- 医生/管理员/医院可见 -->
        <el-menu-item index="/doctor" v-if="['admin', 'doctor', 'hospital'].includes(userRole)">
          <el-icon><DataLine /></el-icon>
          <span>数据管理</span>
        </el-menu-item>

        <!-- 医生可见 - 数据上传 -->
        <el-menu-item index="/doctor/upload" v-if="userRole === 'doctor'">
          <el-icon><Upload /></el-icon>
          <span>数据上传</span>
        </el-menu-item>

        <!-- 统计分析 -->
        <el-menu-item index="/statistics" v-if="['admin', 'hospital'].includes(userRole)">
           <el-icon><PieChart /></el-icon>
           <span>数据统计</span>
        </el-menu-item>
        
         <el-menu-item index="/analysis" v-if="['admin', 'doctor'].includes(userRole)">
           <el-icon><TrendCharts /></el-icon>
           <span>数据分析</span>
        </el-menu-item>

         <el-menu-item index="/test" v-if="userRole === 'admin'">
           <el-icon><Setting /></el-icon>
           <span>系统测试</span>
        </el-menu-item>

      </el-menu>
    </el-aside>

    <el-container>
      <!-- 顶部栏 -->
      <el-header class="header">
        <div class="header-left">
          <h2>医疗数据分析系统</h2>
          <span class="sub-title">MEDICAL DATA ANALYSIS SYSTEM</span>
        </div>
        <div class="header-right">
          <el-tag type="success" effect="dark" class="status-tag">
            <el-icon><CircleCheckFilled /></el-icon> 登录成功
          </el-tag>
          
          <el-tag effect="plain" round class="role-tag">{{ roleName }}</el-tag>
          
          <el-dropdown @command="handleCommand">
            <span class="user-dropdown">
              {{ username }}
              <el-icon class="el-icon--right"><arrow-down /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile">个人资料</el-dropdown-item>
                <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          
          <el-icon class="setting-icon"><Setting /></el-icon>
        </div>
      </el-header>

      <!-- 主要内容区域 -->
      <el-main class="main-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
        
        <div class="footer">
          © 2026 医疗数据分析系统 v1.0 | Powered by Privacy Computing
        </div>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '../store/user'
import { 
  Monitor, HomeFilled, User, OfficeBuilding, 
  DataLine, PieChart, TrendCharts, Setting,
  CircleCheckFilled, ArrowDown, Upload, Odometer
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const activeMenu = computed(() => route.path)
const userRole = computed(() => userStore.userRole)
const username = computed(() => userStore.username)

const roleName = computed(() => {
  const map = {
    'admin': '管理员',
    'hospital': '医院',
    'doctor': '医生'
  }
  return map[userRole.value] || userRole.value
})

const handleCommand = (command) => {
  if (command === 'logout') {
    ElMessageBox.confirm('确认退出登录吗?', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    }).then(() => {
      userStore.logout()
      router.push('/login')
      ElMessage.success('已退出登录')
    })
  } else if (command === 'profile') {
    router.push('/')
  }
}
</script>

<style scoped>
.layout-container {
  height: 100vh;
  background-color: #f5f7fa;
}

.aside {
  background-color: #fff;
  border-right: 1px solid #e6e6e6;
  display: flex;
  flex-direction: column;
}

.logo {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #409EFF;
  font-weight: bold;
  font-size: 18px;
  border-bottom: 1px solid #f0f0f0;
  gap: 10px;
}

.el-menu-vertical {
  border-right: none;
  flex: 1;
}

.header {
  background-color: #fff;
  border-bottom: 1px solid #e6e6e6;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 20px;
  height: 60px;
}

.header-left h2 {
  margin: 0;
  font-size: 18px;
  color: #303133;
  line-height: 1.2;
}

.sub-title {
  font-size: 10px;
  color: #909399;
  letter-spacing: 1px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 15px;
}

.status-tag {
  display: flex;
  align-items: center;
  gap: 5px;
}

.role-tag {
  background-color: #fffbf0;
  color: #e6a23c;
  border-color: #faecd8;
}

.user-dropdown {
  cursor: pointer;
  display: flex;
  align-items: center;
  color: #606266;
  font-weight: 500;
}

.setting-icon {
  font-size: 18px;
  color: #909399;
  cursor: pointer;
}

.main-content {
  padding: 20px;
  display: flex;
  flex-direction: column;
  height: calc(100vh - 60px);
  overflow-y: auto;
}

.footer {
  margin-top: auto;
  text-align: center;
  color: #909399;
  font-size: 12px;
  padding: 20px 0 0;
}

/* 路由切换动画 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
