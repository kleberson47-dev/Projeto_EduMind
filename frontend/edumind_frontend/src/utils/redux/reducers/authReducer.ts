import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import type { PayloadAction } from '@reduxjs/toolkit'

import type { User } from '../../../models/User'
import { getCurrentUser } from '../../../services/userService'

export type AuthStatus = 'idle' | 'loading' | 'ready' | 'error'

export interface AuthState {
  user: User | null
  status: AuthStatus
}

export const initialAuthState: AuthState = {
  user: null,
  status: 'idle',
}

// O token chega por parâmetro para o slice não depender da sessão (que, por sua vez, usa o store).
export const fetchCurrentUser = createAsyncThunk(
  'auth/fetchCurrentUser',
  (token: string) => getCurrentUser(token),
)

const authSlice = createSlice({
  name: 'auth',
  initialState: initialAuthState,
  reducers: {
    setUser: (state, action: PayloadAction<User>) => {
      state.user = action.payload
      state.status = 'ready'
    },
    clearUser: () => initialAuthState,
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchCurrentUser.pending, (state) => {
        state.status = 'loading'
      })
      .addCase(fetchCurrentUser.fulfilled, (state, action) => {
        state.user = action.payload
        state.status = 'ready'
      })
      .addCase(fetchCurrentUser.rejected, (state) => {
        state.user = null
        state.status = 'error'
      })
  },
})

export const { clearUser, setUser } = authSlice.actions
export default authSlice.reducer
