import { useNavigate } from 'react-router'
import AuthForm from '../components/AuthForm'
import { api } from '../api'
import { useAuth } from '../AuthContext'

export default function RegisterPage() {
  const { login } = useAuth()
  const navigate = useNavigate()

  async function handleRegister(email, password) {
    await api.register(email, password)
    await login(email, password)
    navigate('/')
  }

  return (
    <AuthForm
      title="Create an account"
      submitLabel="Register"
      onSubmit={handleRegister}
      footer={{ text: 'Already have an account?', linkLabel: 'Log in', to: '/login' }}
    />
  )
}