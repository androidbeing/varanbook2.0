import type { InjectionKey, Ref } from 'vue'

/** Whether the StaffTable around a row is shown as a list. */
export const STACKED: InjectionKey<Ref<boolean>> = Symbol('stacked')
