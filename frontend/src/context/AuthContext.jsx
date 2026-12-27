import { createContext, useContext, useState, useEffect, useCallback } from 'react'
import {
  getToken,
  setToken,
  removeToken,
  register,
  login,
  getMe,
} from "../api/auth"

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const loadUser = useCallback(async () => {
    const token = getToken()
    if (!token) {
      setLoading(false)
      return
    }

    try {
      const data = await getMe(token)
      setUser(data)
    } catch (err) {
      removeToken()
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadUser()
  }, [loadUser])

  async function handleRegister(formData) {
    await register(formData)
    const data = await login(formData.email, formData.password)
    setToken(data.access_token)
    const me = await getMe(data.access_token)
    setUser(me)
  }

  async function handleLogin(email, password) {
    const data = await login(email, password)
    setToken(data.access_token)
    const me = await getMe(data.access_token)
    setUser(me)
  }

  function handleLogout() {
    removeToken()
    setUser(null)
  }

  const value = {
    user,
    loading,
    isAuthenticated: !!user,
    register: handleRegister,
    login: handleLogin,
    logout: handleLogout,
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
