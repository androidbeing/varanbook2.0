<template>
  <InviteForm v-if="inviting" :button="t('staff.make')" :send="api.invite" @invited="show" />
  <template v-else>
    <InvitedPanel v-if="invited" :invited="invited" :centre="centre?.tenant_name ?? t('add.ourCentre')" />
    <StaffAccounts :centre="centre?.tenant_name ?? t('add.ourCentre')" />
  </template>
  <div v-if="isKnown">
    <v-btn variant="outlined" color="primary" @click="inviting = !inviting">{{ t(inviting ? 'member.cancel' : 'staff.invite') }}</v-btn>
  </div>
</template>

<script lang="ts" setup>
import { computed, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { staffApi, type Invited } from '@/api/staff'
import { useCentre } from '@/flows/matches/useCentre'
import InvitedPanel from '@/flows/staff/InvitedPanel.vue'
import InviteForm from '@/flows/staff/InviteForm.vue'
import StaffAccounts from '@/flows/staff/StaffAccounts.vue'

const { t } = useI18n()
const centre = useCentre()
const api = staffApi()
const { data } = useQuery({ queryKey: ['staff', 'own'], queryFn: api.list, staleTime: 0 })
/** An older server knows no invitations. */
const isKnown = computed(() => !!data.value)

const inviting = ref(false)
const invited = ref<Invited>()
function show(person: Invited) {
  invited.value = person
  inviting.value = false
}
</script>
