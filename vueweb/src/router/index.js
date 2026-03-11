import { createRouter, createWebHashHistory } from 'vue-router'
import { useUserStore } from '../store/user'
import Login from '../views/Login.vue'
import Layout from '../layout/Layout.vue'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: Login,
    meta: { guest: true }
  },
  {
    path: '/',
    component: Layout,
    meta: { requiresAuth: true },
    children: [
      {
        path: '',
        name: 'Home',
        component: () => import('../views/Home.vue'),
        meta: { title: '首页' }
      },
      {
        path: 'admin',
        name: 'Admin',
        component: () => import('../views/Admin.vue'),
        meta: { role: 'admin', title: '管理员控制台' }
      },
      {
        path: 'admin/users',
        name: 'AdminUsers',
        component: () => import('../views/admin/UserManagement.vue'),
        meta: { role: 'admin', title: '医生管理' }
      },
      {
        path: 'admin/hospitals',
        name: 'AdminHospitals',
        component: () => import('../views/admin/HospitalManagement.vue'),
        meta: { role: 'admin', title: '医院管理' }
      },
      {
        path: 'hospital',
        name: 'Hospital',
        component: () => import('../views/Hospital.vue'),
        meta: { role: 'hospital', title: '医院管理' }
      },
      {
        path: 'hospital/users',
        name: 'HospitalUsers',
        component: () => import('../views/hospital/UserManagement.vue'),
        meta: { role: 'hospital', title: '用户管理' }
      },
      {
        path: 'data',
        name: 'DataManagement',
        component: () => import('../views/DataManagement.vue'),
        meta: { role: ['admin', 'hospital', 'doctor'], title: '数据管理' }
      },
      {
        path: 'doctor/upload',
        name: 'DoctorUpload',
        component: () => import('../views/doctor/DataUpload.vue'),
        meta: { role: 'doctor', title: '数据上传' }
      },
      {
        path: 'about',
        name: 'About',
        component: () => import('../views/About.vue')
      }
    ]
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

// 全局路由守卫
router.beforeEach((to, from, next) => {
  const userStore = useUserStore()
  const isAuthenticated = userStore.isAuthenticated
  const userRole = userStore.userRole

  // 如果路由需要认证且未登录
  // 注意：父路由 requiresAuth，子路由会自动继承，但显式检查更安全
  if (to.matched.some(record => record.meta.requiresAuth) && !isAuthenticated) {
    next({ name: 'Login' })
    return
  }

  // 如果已登录但访问登录页
  if (to.meta.guest && isAuthenticated) {
    next({ name: 'Home' })
    return
  }

  // 权限控制
  if (to.meta.role) {
    // Admin 拥有所有权限
    if (userRole === 'admin') {
      next()
      return
    }
    
    // 其他角色必须严格匹配
    const roles = Array.isArray(to.meta.role) ? to.meta.role : [to.meta.role]
    if (!roles.includes(userRole)) {
      next({ name: 'Home' })
      return
    }
  }

  next()
})

export default router
