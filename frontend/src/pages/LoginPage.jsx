import { useNavigate } from 'react-router'
import AuthForm from '../components/AuthForm'
import { useAuth } from '../AuthContext'

export default function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()

  async function handleLogin(email, password) {
    await login(email, password)
    navigate('/')
  }

  return (
    <AuthForm
      title="Log in"
      submitLabel="Log in"
      onSubmit={handleLogin}
      footer={{ text: 'No account yet?', linkLabel: 'Register', to: '/register' }}
    />
  )
}