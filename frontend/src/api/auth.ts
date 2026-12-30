import client from './client'
import type { AuthTokens, LoginPayload } from '@/types'

export interface Invitation {
  full_name: string
  centre_name: string
  phone: string | null
  email: string | null
}

export const authApi = {
  login(payload: LoginPayload): Promise<AuthTokens> {
    return client.post('/auth/login', payload).then((r) => r.data)
  },

  refresh(refreshToken: string): Promise<AuthTokens> {
    return client
      .post('/auth/refresh', { refresh_token: refreshToken })
      .then((r) => r.data)
  },

  logout(): Promise<void> {
    return client.post('/auth/logout').then(() => undefined)
  },

  me(): Promise<import('@/types').User> {
    return client.get('/users/me').then((r) => r.data)
  },

  requestPasswordReset(email: string): Promise<void> {
    return client.post('/auth/forgot-password', { email }).then(() => undefined)
  },

  confirmPasswordReset(token: string, newPassword: string): Promise<void> {
    return client
      .post('/auth/reset-password', { token, new_password: newPassword })
      .then(() => undefined)
  },

  invitation(token: string): Promise<Invitation> {
    return client.post('/auth/invitation', { token }).then((r) => r.data)
  },

  acceptInvitation(token: string, newPassword: string): Promise<AuthTokens> {
    return client.post('/auth/invitation/accept', { token, new_password: newPassword }).then((r) => r.data)
  },

  loginOtp(phone: string, phoneFirebaseToken: string): Promise<AuthTokens> {
    return client
      .post('/auth/login-otp', { phone, phone_firebase_token: phoneFirebaseToken })
      .then((r) => r.data)
  },

  /**
   * Phone OTP-based password reset.
   * Sends the verified Firebase ID token to the backend, which confirms the
   * phone ownership and returns a one-time password reset token.
   */
  forgotPasswordByPhone(
    phone: string,
    phoneFirebaseToken: string,
  ): Promise<{ reset_token: string }> {
    return client
      .post('/auth/forgot-password-phone', {
        phone,
        phone_firebase_token: phoneFirebaseToken,
      })
      .then((r) => r.data)
  },
}
