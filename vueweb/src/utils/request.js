import axios from 'axios'
import { ElMessage } from 'element-plus'

// 创建 axios 实例
const service = axios.create({
  baseURL: 'http://127.0.0.1:5000/api', // 使用 127.0.0.1 避免 localhost 解析问题
  timeout: 5000 // 请求超时时间
})

// 请求拦截器
service.interceptors.request.use(
  config => {
    // 在发送请求之前做些什么
    console.log('Request Config:', {
      url: config.url,
      baseURL: config.baseURL,
      method: config.method
    })

    let token = localStorage.getItem('token')
    console.log('Current Token:', token) // Debug log
    
    if (token) {
      // 移除可能存在的引号（如果被错误地 JSON.stringify 存储了）
      token = token.replace(/^"|"$/g, '')
      
      if (token !== 'undefined' && token !== 'null') {
         config.headers['Authorization'] = 'Bearer ' + token
         console.log('Set Authorization header:', config.headers['Authorization'])
      }
    }
    return config
  },
  error => {
    // 对请求错误做些什么
    console.log(error) // for debug
    return Promise.reject(error)
  }
)

// 响应拦截器
service.interceptors.response.use(
  response => {
    const res = response.data
    // 这里可以根据后端的响应结构做一些统一处理
    // 例如，如果后端返回 code 不为 200，则抛出错误
    return res
  },
  error => {
    console.log('err' + error) // for debug

    if (error.code === 'ERR_CANCELED' || error.name === 'CanceledError') {
      return Promise.reject(error)
    }

    if (error.config?.silentError) {
      return Promise.reject(error)
    }
    
    if (error.response) {
      const status = error.response.status
      // 401: 未授权 (Token过期/缺失)
      // 422: 无法处理的内容 (Token无效)
      if (status === 401 || status === 422) {
        localStorage.removeItem('token')
        localStorage.removeItem('user')
        
        // 如果当前不在登录页，则跳转
        if (!window.location.hash.includes('#/login')) {
             ElMessage.error('登录状态失效，请重新登录')
             // 强制刷新以重置 Vuex/Pinia 状态，避免路由守卫死循环
             window.location.href = '/#/login'
             window.location.reload()
        }
        return Promise.reject(error)
      }
    }

    ElMessage({
      message: error.response?.data?.error || error.response?.data?.msg || error.message,
      type: 'error',
      duration: 5 * 1000
    })
    return Promise.reject(error)
  }
)

export default service
