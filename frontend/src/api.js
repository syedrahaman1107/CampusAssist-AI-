import axios from 'axios'

export const api = axios.create({ baseURL: '/api/v1' })

export const MODELS = { dialogpt: 'Fine-tuned DialoGPT-small', retrieval: 'Retrieval baseline' }

export const getToken = () => localStorage.getItem('token')
export const setToken = (t) => (t ? localStorage.setItem('token', t) : localStorage.removeItem('token'))

api.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(undefined, (err) => {
  if (err.response?.status === 401 && getToken()) {
    setToken(null)
    window.dispatchEvent(new Event('logout'))
  }
  return Promise.reject(err)
})

export const errorText = (e) => {
  const d = e.response?.data?.detail
  if (Array.isArray(d)) return d.map((x) => x.msg).join(', ')
  return d || (e.response ? `Request failed (${e.response.status})` : 'Cannot reach the server')
}
