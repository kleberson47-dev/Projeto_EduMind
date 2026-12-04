import { useEffect } from 'react'
import type { ReactNode } from 'react'
import { Navigate, Outlet } from 'react-router-dom'

import { SuspenseLoader } from '../components/SuspenseLoader/index'
import { clearAuthSession, getAccessToken, useCurrentUser } from '../features/auth'
import type { UserRole } from '../models/User'

interface PermissionMiddlewareProps {
  allowedRoles: UserRole[]
  children?: ReactNode
}

function getHomePath(role: UserRole): string {
  return role === 'professor' ? '/app/inicio_professor' : '/app/inicio_aluno'
}

// Libera a rota apenas para os papéis informados; os demais voltam para o início do próprio papel.
export function PermissionMiddleware({ allowedRoles, children }: PermissionMiddlewareProps) {
  const { user, status } = useCurrentUser()

  useEffect(() => {
    if (status === 'error') {
      clearAuthSession()
    }
  }, [status])

  if (status === 'ready' && user) {
    if (!allowedRoles.includes(user.role)) {
      return <Navigate to={getHomePath(user.role)} replace />
    }

    return children ?? <Outlet />
  }

  if (status === 'error' || (status === 'idle' && !getAccessToken())) {
    return <Navigate to="/login" replace />
  }

  return <SuspenseLoader />
}
