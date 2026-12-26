<template>
  <div>
    <h1 class="text-h5 font-weight-bold mb-2">Approvals</h1>
    <p class="text-body-2 text-medium-emphasis mb-6">
      People who joined by your link. Other members see them only after you approve.
    </p>

    <div v-if="isPending" class="d-flex justify-center py-12">
      <v-progress-circular indeterminate color="primary" size="48" />
    </div>

    <v-alert v-else-if="isError" type="error" variant="tonal">
      The list could not be loaded.
      <template #append>
        <v-btn variant="text" @click="refetch()">Try again</v-btn>
      </template>
    </v-alert>

    <div v-else-if="!people.length" class="text-center py-12 text-medium-emphasis">
      <v-icon size="64" class="mb-4">mdi-account-check-outline</v-icon>
      <p class="text-h6">Nobody is waiting</p>
    </div>

    <template v-else>
      <v-card v-for="person in people" :key="person.id" rounded="xl" class="mb-3">
        <v-card-text class="d-flex flex-column flex-sm-row align-sm-center ga-3">
          <div class="flex-grow-1">
            <p class="text-subtitle-1 font-weight-bold mb-0">{{ person.full_name || '—' }}</p>
            <p class="text-body-2 text-medium-emphasis mb-0">{{ summary(person) }}</p>
            <p class="text-caption text-medium-emphasis mb-0">
              Joined {{ formatDate(person.created_at) }}
            </p>
          </div>
          <div class="d-flex flex-wrap ga-2">
            <v-btn variant="text" color="primary" :to="`/profiles/${person.id}`">
              View profile
            </v-btn>
            <v-btn
              variant="tonal"
              color="error"
              :disabled="deciding !== null"
              @click="openDecline(person)"
            >
              Decline
            </v-btn>
            <v-btn
              color="success"
              :loading="deciding === person.id && !declining"
              :disabled="deciding !== null"
              @click="approve(person)"
            >
              Approve
            </v-btn>
          </div>
        </v-card-text>
      </v-card>
      <v-pagination
        v-if="pages > 1"
        v-model="page"
        :length="pages"
        :total-visible="5"
        color="primary"
        class="mt-4"
      />
    </template>

    <v-dialog v-model="dialog" max-width="480" :persistent="deciding !== null">
      <v-card rounded="xl" class="pa-2">
        <v-card-title class="text-wrap">Decline {{ declining?.full_name }}?</v-card-title>
        <v-card-text>
          <p class="mb-4">
            They will see your reason. They can correct their profile and ask again.
          </p>
          <v-textarea
            v-model="reason"
            label="Reason"
            variant="outlined"
            rows="3"
            maxlength="500"
            counter
            autofocus
          />
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn :disabled="deciding !== null" @click="dialog = false">Cancel</v-btn>
          <v-btn
            color="error"
            variant="flat"
            :disabled="!reason.trim()"
            :loading="deciding !== null"
            @click="decline"
          >
            Decline
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-snackbar v-model="snack.show" :color="snack.color" timeout="3000" location="bottom end">
      {{ snack.message }}
    </v-snackbar>
  </div>
</template>

<script lang="ts" setup>
import { ref, computed, watch } from 'vue'
import axios from 'axios'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { profilesApi } from '@/api/profiles'
import type { Profile } from '@/types'

const qc = useQueryClient()
const page = ref(1)

const { data, isPending, isError, refetch } = useQuery({
  queryKey: computed(() => ['waiting-profiles', page.value]),
  queryFn: () => profilesApi.waiting(page.value),
})
const people = computed<Profile[]>(() => data.value?.items ?? [])
const pages = computed(() => data.value?.pages ?? 1)

// Deciding about the last person on the last page leaves that page empty.
watch(pages, (count) => {
  if (page.value > count) page.value = count
})

// ── Decisions ────────────────────────────────────────────────────────────────
const deciding = ref<string | null>(null)
const declining = ref<Profile | null>(null)
const dialog = ref(false)
const reason = ref('')
const snack = ref({ show: false, color: 'success', message: '' })

watch(dialog, (open) => {
  if (!open) declining.value = null
})

function openDecline(person: Profile) {
  declining.value = person
  reason.value = ''
  dialog.value = true
}

function approve(person: Profile) {
  return decide(person, () => profilesApi.approve(person.id), 'is approved')
}

async function decline() {
  const person = declining.value
  if (!person) return
  await decide(person, () => profilesApi.decline(person.id, reason.value), 'is declined')
}

async function decide(person: Profile, send: () => Promise<Profile>, outcome: string) {
  deciding.value = person.id
  try {
    await send()
    snack.value = {
      show: true,
      color: 'success',
      message: `${person.full_name || 'This person'} ${outcome}.`,
    }
  } catch (e) {
    const already = axios.isAxiosError(e) && e.response?.data?.code === 'already_decided'
    snack.value = {
      show: true,
      color: already ? 'info' : 'error',
      message: already
        ? 'Someone has already decided about this person.'
        : 'That did not work. Please try again.',
    }
    if (!already) return // keep the reason that was typed
  } finally {
    deciding.value = null
  }
  dialog.value = false
  await Promise.all([
    qc.invalidateQueries({ queryKey: ['waiting-profiles'] }),
    qc.invalidateQueries({ queryKey: ['profiles'] }),
    qc.invalidateQueries({ queryKey: ['profile', person.id] }),
  ])
}

// ── Text ─────────────────────────────────────────────────────────────────────
function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

function summary(person: Profile): string {
  const gender = person.gender ? person.gender[0].toUpperCase() + person.gender.slice(1) : ''
  const born = person.date_of_birth ? `Born ${formatDate(person.date_of_birth)}` : ''
  return (
    [gender, born, person.caste, person.city, person.mobile].filter(Boolean).join(' · ') ||
    'No details yet'
  )
}
</script>
