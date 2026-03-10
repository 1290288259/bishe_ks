import { defineStore } from 'pinia'
import request from '../utils/request'

export const useUserStore = defineStore('user', {
  state: () => ({
    token: localStorage.getItem('token') || '',
    user: JSON.parse(localStorage.getItem('user')) || null,
  }),
  getters: {
    isAuthenticated: (state) => !!state.token,
    userRole: (state) => state.user?.role || '',
    username: (state) => state.user?.username || ''
  },
  actions: {
    async login(username, password) {
      try {
        const response = await request.post('/auth/login', { username, password })
        const { access_token, user } = response // request.js 已经处理了 response.data
        
        this.token = access_token
        this.user = user
        
        localStorage.setItem('token', access_token)
        localStorage.setItem('user', JSON.stringify(user))
        
        return true
      } catch (error) {
        console.error('Login failed:', error)
        throw error // request.js 已经处理了错误信息，直接抛出即可，或者抛出 error.message
      }
    },
    
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('token')
      localStorage.removeItem('user')
    },
    
    async register(userData) {
      await request.post('/auth/register', userData)
      return true
    }
  }
})
