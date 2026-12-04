import { useEffect } from 'react'

import { useAppDispatch, useAppSelector } from '../../../utils/redux/hooks'
import { fetchCurrentUser } from '../../../utils/redux/reducers/authReducer'
import { getAccessToken } from '../session'

// Garante que o usuário logado esteja no estado global e o devolve com o status da busca.
export function useCurrentUser() {
  const dispatch = useAppDispatch()
  const user = useAppSelector((state) => state.auth.user)
  const status = useAppSelector((state) => state.auth.status)

  useEffect(() => {
    const token = getAccessToken()

    if (status === 'idle' && token) {
      void dispatch(fetchCurrentUser(token))
    }
  }, [dispatch, status])

  return { user, status }
}
