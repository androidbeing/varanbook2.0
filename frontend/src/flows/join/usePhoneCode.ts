import { onBeforeUnmount, ref } from 'vue'
import {
  RecaptchaVerifier,
  signInWithPhoneNumber,
  type ConfirmationResult,
} from 'firebase/auth'
import { firebaseAuth } from '@/plugins/firebase'
import { i18n } from '@/plugins/i18n'

const PROBLEMS: Record<string, string> = {
  'auth/invalid-phone-number': 'phoneWrong',
  'auth/invalid-verification-code': 'codeWrong',
  'auth/code-expired': 'codeExpired',
  'auth/too-many-requests': 'tooMany',
  'auth/network-request-failed': 'noConnection',
}

/** Proves that someone holds a phone, with a code that Firebase sends by SMS. */
export function usePhoneCode() {
  /** A key under `code` in src/locales. */
  const problem = ref<string>()
  let sent: ConfirmationResult | undefined
  let robotCheck: { box: HTMLElement; verifier: RecaptchaVerifier } | undefined

  function removeRobotCheck() {
    robotCheck?.verifier.clear()
    robotCheck?.box.remove()
    robotCheck = undefined
  }
  onBeforeUnmount(removeRobotCheck)

  async function attempt<T>(work: () => Promise<T>, otherwise: string): Promise<T | undefined> {
    problem.value = undefined
    try {
      return await work()
    } catch (error: any) {
      problem.value = PROBLEMS[error?.code] ?? otherwise
    }
  }

  /** Returns whether the SMS is on its way. */
  async function send(phone: string): Promise<boolean> {
    sent = await attempt(async () => {
      // It cannot be used twice in the same element.
      removeRobotCheck()
      const box = document.body.appendChild(document.createElement('div'))
      const verifier = new RecaptchaVerifier(firebaseAuth, box, { size: 'invisible' })
      robotCheck = { box, verifier }
      firebaseAuth.languageCode = i18n.global.locale.value
      return signInWithPhoneNumber(firebaseAuth, phone, verifier)
    }, 'notSent')
    return !!sent
  }

  /** Returns the proof for our server if the code is right. */
  function check(code: string): Promise<string | undefined> {
    return attempt(async () => (await sent!.confirm(code)).user.getIdToken(), 'notChecked')
  }

  return { problem, send, check }
}
