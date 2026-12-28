<template>
  <InfoPanel :title="t('member.notes')">
    <p class="quiet">{{ t('member.notesText') }}</p>
    <ul v-if="notes.length">
      <li v-for="note in notes" :key="note.id">
        <p>{{ note.body }}</p>
        <span class="quiet">
          {{ day(note.created_at) }}
          <button type="button" :disabled="busy" @click="remove(note.id)">{{ t('member.removeNote') }}</button>
        </span>
      </li>
    </ul>
    <form v-if="writing" @submit.prevent="add">
      <TextArea v-model="text" :label="t('member.note')" :maxlength="1000" />
      <div><v-btn type="submit" color="primary" :loading="busy" :disabled="!text.trim()">{{ t('member.saveNote') }}</v-btn></div>
    </form>
    <div v-else><v-btn variant="outlined" color="primary" @click="writing = true">{{ t('member.addNote') }}</v-btn></div>
    <p v-if="failed" class="failed" role="alert">{{ t('member.failed') }}</p>
  </InfoPanel>
</template>

<script lang="ts" setup>
import { ref } from 'vue'
import { useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { centreApi } from '@/api/centre'
import InfoPanel from '@/design/InfoPanel.vue'
import TextArea from '@/design/TextArea.vue'
import { useDates } from '@/design/useDates'
import type { StaffNote } from '@/types'

const props = defineProps<{ profileId: string; notes: StaffNote[] }>()
const { t } = useI18n()
const { day } = useDates()
const queries = useQueryClient()
const writing = ref(false)
const text = ref('')
const busy = ref(false)
const failed = ref(false)

async function change(send: () => Promise<unknown>): Promise<boolean> {
  busy.value = true
  failed.value = false
  try {
    await send()
    await queries.invalidateQueries({ queryKey: ['member', props.profileId] })
    return true
  } catch {
    failed.value = true
    return false
  } finally {
    busy.value = false
  }
}

async function add() {
  if (await change(() => centreApi.addNote(props.profileId, text.value))) {
    text.value = ''
    writing.value = false
  }
}

const remove = (id: string) => change(() => centreApi.removeNote(id))
</script>

<style scoped>
p {
  margin: 0;
  white-space: pre-line;
}

.quiet {
  color: var(--vb-quiet);
  font-size: 15px;
}

.failed {
  color: var(--vb-rose);
  font-weight: 600;
}

ul {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

button[type='button']:not(.v-btn) {
  min-width: 44px;
  min-height: 44px;
  padding: 0 8px;
  border: 0;
  background: none;
  color: var(--vb-blue);
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}
</style>
